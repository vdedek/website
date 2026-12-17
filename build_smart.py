#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Smart Portfolio Build Script
Uses ludomancer.html as template and fills it with data from markdown files
+ Taxonomy system for project tagging and related projects
"""

import os
import re
import sys
import shutil
import argparse
import json
import urllib.parse
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from datetime import datetime

# Import image processor
try:
    from image_processor import generate_responsive_versions
    IMAGE_PROCESSOR_AVAILABLE = True
except ImportError:
    IMAGE_PROCESSOR_AVAILABLE = False
    print("⚠️  Warning: image_processor.py not found. Images will be copied without optimization.")

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# Paths
LOGSEQ_DIR = Path('logseq-data/pages')
LOGSEQ_ASSETS = Path('logseq-data/assets')
EN_DIR = Path('en')
CZ_DIR = Path('cz')
PROJECTS_DIR = EN_DIR / 'projects'
IMAGES_DIR = Path('assets/images')
TEMPLATE_FILE = Path(__file__).parent / 'templates' / 'project.html'
TAXONOMY_DIR = Path('taxonomy')
MASTER_TAGS_FILE = TAXONOMY_DIR / 'master_tags.json'
TAG_DESCRIPTIONS_FILE = TAXONOMY_DIR / 'tag_descriptions.json'
PENDING_TAGS_FILE = TAXONOMY_DIR / 'new_tags_pending.json'
TRANSLATIONS_FILE = Path('translations.json')

# ============================================================================
# LOCALIZATION FUNCTIONS
# ============================================================================

def load_translations() -> Dict:
    """Load translations from translations.json"""
    if not TRANSLATIONS_FILE.exists():
        print(f"⚠️  Warning: translations.json not found. Using English defaults.")
        return {"en": {}, "cz": {}}
    return load_json(TRANSLATIONS_FILE)

def detect_language(md_file: Path) -> str:
    """
    Detect language from markdown filename.
    Files with ___CZ suffix are Czech, others are English.
    
    Examples:
        Changeling.md → 'en'
        Changeling___CZ.md → 'cz'
    """
    if '___CZ' in md_file.stem or '___cz' in md_file.stem:
        return 'cz'
    return 'en'

def get_output_dirs(language: str) -> Tuple[Path, Path]:
    """
    Get output directories based on language.
    Returns: (language_dir, projects_dir)
    """
    if language == 'cz':
        lang_dir = CZ_DIR
        projects_dir = lang_dir / 'projects'
    else:
        lang_dir = EN_DIR
        projects_dir = lang_dir / 'projects'
    
    return lang_dir, projects_dir

def translate(key: str, language: str, translations: Dict, category: str = 'common') -> str:
    """
    Get translation for a key in specified language.
    Falls back to English if translation not found.
    
    Args:
        key: Translation key (e.g., 'documentation', 'year')
        language: Language code ('en' or 'cz')
        translations: Translations dict loaded from JSON
        category: Category in translations dict ('common', 'project_types', 'metadata')
    
    Returns:
        Translated string
    """
    try:
        return translations[language][category][key]
    except KeyError:
        # Fallback to English
        try:
            return translations['en'][category][key]
        except KeyError:
            # Last fallback: return key itself
            return key.replace('_', ' ').title()

def translate_project_type(type_string: str, language: str, translations: Dict) -> str:
    """
    Translate project type string (can be comma-separated list).
    Examples:
        'installation, audio' → 'Instalace, Audio' (CZ)
        'performance' → 'Performance' (CZ)
    
    Args:
        type_string: Type string from metadata (e.g., 'installation, audio')
        language: Language code ('en' or 'cz')
        translations: Translations dict
    
    Returns:
        Translated type string
    """
    if not type_string or language == 'en':
        # Return as-is for English or empty
        return type_string.title() if type_string else ''
    
    # Split by comma and translate each part
    types = [t.strip().lower() for t in type_string.split(',')]
    translated_parts = []
    
    for type_part in types:
        # Try to get translation (keys use underscores: 'group exhibition' -> 'group_exhibition')
        key = re.sub(r'\s+', '_', type_part)
        translated = translate(key, language, translations, category='project_types')
        translated_parts.append(translated)
    
    result = ', '.join(translated_parts)
    return result[:1].upper() + result[1:]

# ============================================================================
# TAXONOMY SYSTEM FUNCTIONS
# ============================================================================

def load_json(filepath: Path) -> Dict:
    """Load JSON file, return empty dict if not found"""
    if not filepath.exists():
        return {}
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_json(filepath: Path, data: Dict):
    """Save dictionary to JSON file"""
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def extract_tags_from_metadata(metadata: Dict) -> List[str]:
    """Extract #tags from metadata['tag'] field"""
    if 'tag' not in metadata:
        return []
    
    tags_str = metadata['tag']
    # Extract all #tag patterns (including & for D&D)
    tags = re.findall(r'#([\w/\-&]+)', tags_str)
    return [f"#{tag}" for tag in tags]

def calculate_tag_idf_weights(all_projects: List[Tuple[Path, Dict]]) -> Dict[str, float]:
    """
    Calculate IDF (Inverse Document Frequency) weights for all tags.
    Rare tags get higher weights, common tags get lower weights.
    
    Returns: dict mapping tag -> IDF weight
    """
    import math
    
    tag_counts = {}
    total_projects = len(all_projects)
    
    # Count how many projects use each tag
    for md_file, metadata in all_projects:
        project_tags = extract_tags_from_metadata(metadata)
        for tag in project_tags:
            tag_clean = tag.lstrip('#')
            tag_counts[tag_clean] = tag_counts.get(tag_clean, 0) + 1
    
    # Calculate IDF weights
    idf_weights = {}
    for tag, count in tag_counts.items():
        # IDF formula: log(total_docs / docs_with_term)
        # Add 1 to smooth and avoid log(1) = 0
        idf_weights[tag] = math.log((total_projects + 1) / (count + 1)) + 1
    
    return idf_weights


def calculate_tag_similarity(tags1: List[str], tags2: List[str], master_tags: Dict, 
                             idf_weights: Optional[Dict[str, float]] = None) -> float:
    """
    Calculate similarity between two tag sets (0.0-1.0)
    
    Args:
        tags1, tags2: Lists of tags to compare
        master_tags: Master taxonomy dict with hierarchies and clusters
        idf_weights: Optional IDF weights dict. If provided, rare tags have higher importance.
    
    Returns:
        Similarity score 0.0-1.0
    """
    if not tags1 or not tags2:
        return 0.0
    
    # Remove # prefix for comparison
    set1 = set(tag.lstrip('#') for tag in tags1)
    set2 = set(tag.lstrip('#') for tag in tags2)
    
    def get_weight(tag: str) -> float:
        """Get IDF weight for tag, or 1.0 if no IDF weights provided"""
        if idf_weights is None:
            return 1.0
        return idf_weights.get(tag, 1.0)
    
    # Exact matches with IDF weighting
    exact_matches = set1 & set2
    score = sum(get_weight(tag) for tag in exact_matches)
    
    # Hierarchical matches (e.g., 'audio' matches 'audio/spatial')
    hierarchies = master_tags.get('tag_relationships', {}).get('hierarchical', {})
    for parent, children in hierarchies.items():
        parent_clean = parent.lstrip('#')
        children_clean = [c.lstrip('#') for c in children]
        
        # Check if one has parent and other has child
        has_parent_1 = parent_clean in set1
        has_parent_2 = parent_clean in set2
        has_child_1 = any(c in set1 for c in children_clean)
        has_child_2 = any(c in set2 for c in children_clean)
        
        if (has_parent_1 and has_child_2) or (has_child_1 and has_parent_2):
            # Use average weight of parent and matching child
            matching_child = next((c for c in children_clean if c in (set1 | set2)), parent_clean)
            weight = (get_weight(parent_clean) + get_weight(matching_child)) / 2
            score += 0.7 * weight  # Hierarchical match worth 0.7x
    
    # Cluster matches (related concepts)
    clusters = master_tags.get('tag_relationships', {}).get('related_clusters', {})
    for cluster_name, cluster_tags in clusters.items():
        cluster_clean = set(t.lstrip('#') for t in cluster_tags)
        cluster_match_1 = set1 & cluster_clean
        cluster_match_2 = set2 & cluster_clean
        
        if cluster_match_1 and cluster_match_2 and not (cluster_match_1 & cluster_match_2):
            # Both projects in same cluster but different tags
            common_cluster_tags = cluster_match_1 & cluster_match_2
            cluster_weight = sum(get_weight(tag) for tag in common_cluster_tags)
            score += 0.3 * cluster_weight
    
    # Normalize by maximum possible score from set1
    # (How similar is set2 to the "ideal match" of set1?)
    max_possible = sum(get_weight(tag) for tag in set1)
    if max_possible == 0:
        return 0.0
    
    return min(score / max_possible, 1.0)

def find_related_projects(project_metadata: Dict, all_projects: List[Tuple[Path, Dict]], master_tags: Dict, max_results: int = 4) -> List[Dict]:
    """Find related projects based on tag similarity with IDF weighting"""
    
    project_tags = extract_tags_from_metadata(project_metadata)
    if not project_tags:
        return []
    
    # Calculate IDF weights for all tags across all projects
    idf_weights = calculate_tag_idf_weights(all_projects)
    
    # Calculate similarity for each project
    similarities = []
    for md_file, other_metadata in all_projects:
        # Skip self
        if other_metadata.get('name-en') == project_metadata.get('name-en'):
            continue
        
        # Skip Czech localized versions (___CZ files) to avoid duplicates
        if '___CZ' in md_file.stem or '___cz' in md_file.stem:
            continue
        
        other_tags = extract_tags_from_metadata(other_metadata)
        if not other_tags:
            continue
        
        similarity = calculate_tag_similarity(project_tags, other_tags, master_tags, idf_weights)
        
        if similarity > 0.2:  # Minimum threshold
            matching_tags = list(set(project_tags) & set(other_tags))
            # Get project name - decode URL-encoded filename if name-en not available
            project_name = other_metadata.get('name-en')
            if not project_name:
                project_name = urllib.parse.unquote(md_file.stem)
            
            similarities.append({
                'name': project_name,
                'slug': slugify(project_name),
                'year': other_metadata.get('year', 'TBD'),
                'similarity': similarity,
                'matching_tags': matching_tags
            })
    
    # Sort by similarity and return top N
    similarities.sort(key=lambda x: x['similarity'], reverse=True)
    return similarities[:max_results]

def get_all_project_metadata() -> List[Tuple[Path, Dict]]:
    """Load metadata from all project markdown files"""
    projects = []
    
    for md_file in LOGSEQ_DIR.glob('*.md'):
        # Skip template and non-project files
        if md_file.stem.startswith('_') or md_file.stem in ['contents', 'Contact', 'CV', 'Projects']:
            continue
        
        try:
            with open(md_file, 'r', encoding='utf-8') as f:
                content = f.read()
            metadata = parse_metadata(content)
            
            # Only include projects with year (actual projects)
            if 'year' in metadata:
                projects.append((md_file, metadata))
        except Exception as e:
            print(f"Warning: Could not parse {md_file.name}: {e}")
            continue
    
    return projects

def suggest_tags_llm(project_content: str, project_metadata: Dict, master_tags: Dict, tag_descriptions: Dict) -> Optional[Dict]:
    """
    Call LLM to suggest tags for a project.
    Returns: {
        'selected_tags': [...],
        'reasoning': '...',
        'confidence': 0.85,
        'new_tags_suggested': [...]
    }
    
    NOTE: This is a placeholder. Implement with your preferred LLM API:
    - OpenAI API
    - Anthropic Claude API  
    - Local model (Ollama, etc.)
    """
    print("\n⚠️  LLM tagging not yet implemented!")
    print("    To implement, edit suggest_tags_llm() function in build_smart.py")
    print("    Use taxonomy/llm_tagging_prompt_example.md as reference")
    print()
    
    # Return None to indicate LLM not available
    return None

def prompt_user_for_tags(suggested_tags: List[str], project_name: str) -> Tuple[List[str], bool]:
    """Show suggested tags and let user approve/edit"""
    print(f"\n📋 Suggested tags for: {project_name}")
    print(f"   {', '.join(suggested_tags)}")
    print()
    
    response = input("✓ Accept these tags? [Y/n/e(dit)]: ").strip().lower()
    
    if response == 'n':
        return [], False
    elif response == 'e':
        print("\nEnter tags (comma-separated, with #):")
        custom_tags = input("> ").strip()
        tags = [t.strip() for t in custom_tags.split(',') if t.strip()]
        return tags, True
    else:
        return suggested_tags, True

# ============================================================================
# ORIGINAL FUNCTIONS
# ============================================================================

def convert_markdown_formatting(text):
    """Convert markdown formatting to HTML (links, italic, bold, highlighted)"""
    if not text:
        return text
    # Convert [text](url) to <a href="url">text</a>
    text = re.sub(r'\[([^\]]+)\]\(([^\)]+)\)', r'<a href="\2" target="_blank">\1</a>', text)
    # Convert **text** to <strong>text</strong> (bold) - must be before *text*
    text = re.sub(r'\*\*([^\*]+)\*\*', r'<strong>\1</strong>', text)
    # Convert *text* to <em>text</em> (italic)
    text = re.sub(r'\*([^\*]+)\*', r'<em>\1</em>', text)
    # Convert ==text== to <span class="highlighted">text</span> (highlighted)
    text = re.sub(r'==([^=]+)==', r'<span class="highlighted">\1</span>', text)
    return text

def parse_exhibitions_list(content):
    """
    Parse exhibitions:: with sub-properties from markdown.
    Returns list of dicts with exhibition info.
    
    Format:
    - exhibitions::
        - Sep-Nov 2023: Solo Exhibition, Gallery Name
          start:: [[date]]
          end:: [[date]]
          place:: Name
          town:: City
          country:: Country
          venue-type:: type
          link:: [text](url)
    """
    exhibitions = []
    lines = content.split('\n')
    in_exhibitions = False
    current_exhibition = None
    
    for i, line in enumerate(lines):
        # Start of exhibitions list
        if 'exhibitions::' in line.lower():
            in_exhibitions = True
            continue
        
        if in_exhibitions:
            stripped = line.lstrip()
            indent_level = len(line) - len(stripped)
            
            # Stop if we hit a non-indented bullet or new section
            if stripped.startswith('- #') or (stripped.startswith('-') and indent_level == 0 and not stripped.startswith('- \t')):
                break
            
            # Main exhibition item (tab-indented bullet with title)
            if stripped.startswith('- ') and indent_level == 1:  # Single tab
                # Save previous exhibition
                if current_exhibition:
                    exhibitions.append(current_exhibition)
                
                # Start new exhibition
                title = stripped[2:].strip()
                current_exhibition = {
                    'title': title,
                    'properties': {}
                }
            
            # Sub-properties (double-tab indented)
            elif '::' in stripped and indent_level >= 2 and current_exhibition:
                # Parse property
                match = re.match(r'^([a-z-]+)::\s*(.+)$', stripped.strip())
                if match:
                    key = match.group(1)
                    value = match.group(2).strip()
                    # Clean up wiki links [[...]] and markdown links
                    value = re.sub(r'\[\[([^\]]+)\]\]', r'\1', value)
                    current_exhibition['properties'][key] = value
    
    # Don't forget last exhibition
    if current_exhibition:
        exhibitions.append(current_exhibition)
    
    return exhibitions


def parse_metadata(content):
    """Parse metadata from markdown file (key:: value format)"""
    metadata = {}
    lines = content.split('\n')
    
    # Fields that support custom text format: "Text | URL"
    custom_text_fields = ['audio-url-cz', 'audio-url-en', 'video', 'pdf']
    
    for line in lines:
        if '::' in line and not line.strip().startswith('-'):
            match = re.match(r'^([a-z-]+)::\s*(.+)$', line.strip())
            if match:
                key = match.group(1)
                value = match.group(2).strip()
                # Clean up wiki links [[...]]
                value = re.sub(r'\[\[([^\]]+)\]\]', r'\1', value)
                
                # Parse custom text format for specific fields: "Text | URL"
                if key in custom_text_fields and ' | ' in value:
                    parts = value.split(' | ', 1)
                    button_text = parts[0].strip()
                    url = parts[1].strip()
                    # Store both text and URL
                    metadata[key] = url  # Keep URL as main value for backward compatibility
                    metadata[f'{key}-text'] = button_text  # Store custom text
                else:
                    metadata[key] = value
    
    # Parse exhibitions list separately
    exhibitions = parse_exhibitions_list(content)
    if exhibitions:
        metadata['exhibitions_list'] = exhibitions
    
    return metadata

def extract_content_sections(content):
    """Extract text sections from markdown - preserves order"""
    sections = {
        'content': [],  # Simple list in order: [{'type': 'header'/'paragraph'/'quote', ...}]
        'images': [],
        'image_captions': {},  # {image_filename: {'caption': '...', 'link': '...'}}
        'image_group_captions': {}  # {image_index: 'caption text'} - captions before image groups
    }
    
    lines = content.split('\n')
    i = 0
    
    while i < len(lines):
        line = lines[i].strip()
        
        # Skip metadata (both top-level and indented id:: lines)
        if ('::' in line and not line.startswith('-')) or line.strip().startswith('id::'):
            i += 1
            continue
        
        # Extract images with optional captions and links
        # Use non-greedy match (.+?) to handle filenames with parentheses
        img_match = re.search(r'!\[([^\]]*)\]\(\.\.\/assets\/(.+?\.[a-zA-Z0-9]+)\)', line)
        if img_match:
            alt_text = img_match.group(1)  # This will be used as tooltip
            img_filename = img_match.group(2)
            sections['images'].append(img_filename)
            
            # Check for caption/link after image (on same line)
            rest_of_line = line[img_match.end():].strip()
            caption_data = {}
            
            # Store alt text as tooltip
            if alt_text and alt_text not in ['-', '']:
                caption_data['tooltip'] = alt_text
            
            # Check for wikilink [[Page Name]] on same line
            wikilink_match = re.search(r'\[\[([^\]]+)\]\]', rest_of_line)
            if wikilink_match:
                caption_data['link'] = wikilink_match.group(1)
            
            # Check for text caption on same line
            text_caption = re.sub(r'\[\[[^\]]+\]\]', '', rest_of_line).strip()
            if text_caption and text_caption not in ['-', '']:
                caption_data['caption'] = text_caption
            
            # Also check NEXT line if indented (caption on separate line)
            if i + 1 < len(lines):
                next_line = lines[i + 1]
                if next_line.startswith('  ') and not next_line.strip().startswith('id::') and not next_line.strip().startswith('!['):
                    indented_caption = next_line.strip()
                    # Check for wikilink
                    wikilink_match_next = re.search(r'\[\[([^\]]+)\]\]', indented_caption)
                    if wikilink_match_next:
                        caption_data['link'] = wikilink_match_next.group(1)
                    # Get text (remove wikilink)
                    indented_text = re.sub(r'\[\[[^\]]+\]\]', '', indented_caption).strip()
                    if indented_text and indented_text not in ['-', '']:
                        caption_data['caption'] = indented_text
                    i += 1  # Skip next line since we processed it
            
            if caption_data:
                sections['image_captions'][img_filename] = caption_data
            
            i += 1
            continue
        
        # UNIVERSAL HEADER PARSING: Any line starting with "- ####"
        if line.startswith('- ####'):
            # Extract section title (everything after ####, remove trailing : if present)
            title_match = re.search(r'####\s*(.+?)(:?)$', line)
            if not title_match:
                i += 1
                continue
                
            section_title = title_match.group(1).strip()
            section_data = {
                'type': 'header',
                'title': section_title,
                'collapsed': False,
                'collapsed_type': None,  # None, 'full', or 'read-more'
                'content': []
            }
            
            i += 1  # Move to next line
            
            # Check for collapsed directive (Logseq native)
            if i < len(lines) and 'collapsed::' in lines[i]:
                section_data['collapsed'] = True
                section_data['collapsed_type'] = 'full'  # Whole section collapsed
                i += 1
            
            # Check for show-first-paragraph directive (our custom)
            if i < len(lines) and 'show-first-paragraph::' in lines[i]:
                section_data['collapsed'] = True
                section_data['collapsed_type'] = 'read-more'  # First paragraph visible
                i += 1
            
            # Skip block reference if present
            if i < len(lines) and '((' in lines[i]:
                i += 1
            
            # Read section content (indented lines)
            while i < len(lines) and lines[i].startswith('\t'):
                content_line = lines[i].strip()
                if content_line.startswith('id::'):
                    i += 1
                    continue
                
                # Check if this is a quote (- > text)
                is_quote = False
                if content_line.startswith('- >'):
                    is_quote = True
                    content_line = content_line[3:].strip()  # Remove "- >"
                elif content_line.startswith('- '):
                    content_line = content_line[2:].strip()  # Remove "- "
                
                # Convert markdown formatting
                content_line = convert_markdown_formatting(content_line)
                if content_line:
                    section_data['content'].append({
                        'text': content_line,
                        'is_quote': is_quote
                    })
                i += 1
            
            if section_data['content']:
                sections['content'].append(section_data)
            continue
        
        # Extract quotes (lines with > or inside tabs)
        # Formats: "> text", "- > text", or old format "- *"text"*"
        if line.startswith('>') or line.startswith('- >') or (line.startswith('-') and '*"' in line and not '„' in line):
            quote_text = line.strip('- \t>*"').strip()
            # Apply markdown formatting to quotes (for italic etc)
            quote_text = convert_markdown_formatting(quote_text)
            if quote_text and len(quote_text) > 20:
                sections['content'].append({
                    'type': 'quote',
                    'text': quote_text
                })
            i += 1
            continue
        
        # Empty bullet line - add spacer for vertical spacing
        if line == '-':
            sections['content'].append({
                'type': 'spacer'
            })
            i += 1
            continue
        
        # Extract regular body paragraphs and image group captions
        if line.startswith('- ') and not line.startswith('- #') and not line.startswith('- !'):
            para = line[2:].strip()
            
            # Skip exhibition list items (they're handled separately by parse_exhibitions_list)
            # They typically look like: "Sep-Nov 2023: Solo Exhibition, ..." or "Prosinec 2024-Únor 2025: Skupinová výstava"
            # Check for date patterns (English or Czech months) followed by colon
            if re.match(r'^[A-ZÚ][a-zřčšžýáíéůú]+-[A-ZÚ][a-zřčšžýáíéůú]+ \d{4}:', para) or \
               re.match(r'^[A-ZÚ][a-zřčšžýáíéůú]+ \d{4}:', para) or \
               ('Exhibition' in para and ':' in para[:30]) or \
               ('výstava' in para.lower() and ':' in para[:50]) or \
               ('Výstava' in para and ':' in para[:50]):
                i += 1
                continue
            
            # Check if next line(s) lead to an image - this is an image group caption
            next_line_idx = i + 1
            is_image_group_caption = False
            if next_line_idx < len(lines):
                # Skip id:: lines and whitespace to find if there's an image following
                check_idx = next_line_idx
                while check_idx < len(lines):
                    check_line = lines[check_idx].strip()
                    if not check_line or check_line.startswith('id::'):
                        # Skip empty lines and id:: lines
                        check_idx += 1
                        continue
                    # Check if this line is an image (with or without bullet)
                    if '![' in check_line:
                        is_image_group_caption = True
                    break
            
            if is_image_group_caption:
                # This is a caption for a group of images
                # Store it with the index of the NEXT image (which will follow)
                para_html = convert_markdown_formatting(para)
                next_image_index = len(sections['images'])  # Index of next image to be added
                sections['image_group_captions'][next_image_index] = para_html
                i += 1
                continue
            
            # Continue reading if next lines are indented (part of same paragraph)
            j = i + 1
            while j < len(lines) and lines[j].startswith('  ') and not lines[j].strip().startswith('!['):
                # Skip id:: lines
                if lines[j].strip().startswith('id::'):
                    j += 1
                    continue
                para += ' ' + lines[j].strip()
                j += 1
            
            if para and len(para) > 30 and not para.startswith('####'):
                para_html = convert_markdown_formatting(para)
                sections['content'].append({
                    'type': 'paragraph',
                    'text': para_html
                })
            i = j
            continue
        
        i += 1
    
    return sections

def slugify(text):
    """
    Convert text to URL-friendly slug without diacritics.
    Examples:
        'Měňavec' → 'menavec'
        'Přízraky' → 'prizraky'
        'Changeling' → 'changeling'
    """
    # Czech diacritics mapping
    diacritics_map = {
        'á': 'a', 'č': 'c', 'ď': 'd', 'é': 'e', 'ě': 'e', 'í': 'i',
        'ň': 'n', 'ó': 'o', 'ř': 'r', 'š': 's', 'ť': 't', 'ú': 'u',
        'ů': 'u', 'ý': 'y', 'ž': 'z',
        'Á': 'a', 'Č': 'c', 'Ď': 'd', 'É': 'e', 'Ě': 'e', 'Í': 'i',
        'Ň': 'n', 'Ó': 'o', 'Ř': 'r', 'Š': 's', 'Ť': 't', 'Ú': 'u',
        'Ů': 'u', 'Ý': 'y', 'Ž': 'z'
    }
    
    # Replace diacritics
    text_no_diacritics = ''.join(diacritics_map.get(c, c) for c in text)
    
    # Convert to lowercase and remove special characters
    slug = re.sub(r'[^\w\s-]', '', text_no_diacritics.lower())
    slug = re.sub(r'[\s_-]+', '-', slug)
    slug = re.sub(r'^-+|-+$', '', slug)
    return slug

def find_generated_image_versions(project_images_dir, project_slug_en, idx):
    """Find already generated responsive versions of image number idx.

    Returns a dict like copy_images_to_project_folder produces, or None.
    Paths are relative to a page in <lang>/projects/.
    """
    folder = project_images_dir.name
    base = f"{project_slug_en}-{idx}"
    found = {}
    for size in ('thumbnail', 'medium', 'full'):
        matches = sorted((project_images_dir / size).glob(f"{base}-{size}.*"))
        if matches:
            found[size] = f"../../assets/images/{folder}/{size}/{matches[0].name}"
    if 'medium' in found or 'full' in found:
        found.setdefault('medium', found.get('full'))
        found.setdefault('full', found.get('medium'))
        return found
    # GIFs are copied without responsive versions: <slug>-<idx>.gif
    gifs = sorted(project_images_dir.glob(f"{base}.*"))
    if gifs:
        rel = f"../../assets/images/{folder}/{gifs[0].name}"
        return {'medium': rel, 'full': rel, 'thumbnail': rel}
    return None

def copy_images_to_project_folder(images, project_slug_en):
    """
    Process images from logseq-data/assets to assets/images/ProjectName/
    Generates responsive versions (thumbnail, medium, full) if PIL is available.
    
    IMPORTANT: Always uses English project slug for folder name to avoid duplication
    between language versions (e.g., both 'Changeling' and 'Měňavec' use same folder 'Changeling/')
    
    Args:
        images: List of image filenames
        project_slug_en: English project slug (used for folder name)
    
    Returns: List of dicts with 'medium' and 'full' paths for each image
    """
    project_images_dir = IMAGES_DIR / project_slug_en.capitalize()
    project_images_dir.mkdir(parents=True, exist_ok=True)
    
    processed_images = []
    
    for idx, img_filename in enumerate(images, start=1):
        source = LOGSEQ_ASSETS / img_filename
        if not source.exists():
            # Originals in logseq-data/assets are not in git. Reuse the responsive
            # versions generated earlier (same project, same image order), so a page
            # can be rebuilt (e.g. its Czech version) without the originals.
            existing = find_generated_image_versions(project_images_dir, project_slug_en, idx)
            if existing:
                processed_images.append(existing)
                print(f"    Reused generated versions: {project_slug_en}-{idx}")
                continue
            print(f"    Warning: Image not found: {source}")
            # Fallback - return simple path
            processed_images.append({
                'medium': f"../../logseq-data/assets/{img_filename}",
                'full': f"../../logseq-data/assets/{img_filename}"
            })
            continue
        
        if IMAGE_PROCESSOR_AVAILABLE:
            # Generate responsive versions
            try:
                print(f"    Processing: {img_filename}")
                versions = generate_responsive_versions(
                    source_path=source,
                    output_dir=project_images_dir,
                    project_slug=project_slug_en,
                    image_index=idx
                )
                # Return medium for display, full for lightbox
                processed_images.append({
                    'medium': versions['medium']['path'],
                    'full': versions['full']['path'],
                    'thumbnail': versions['thumbnail']['path']
                })
            except Exception as e:
                print(f"    ⚠️  Error processing image: {e}")
                # Fallback: copy original
                dest = project_images_dir / img_filename
                shutil.copy2(source, dest)
                rel_path = f"../../assets/images/{project_slug_en.capitalize()}/{img_filename}"
                processed_images.append({
                    'medium': rel_path,
                    'full': rel_path
                })
        else:
            # Fallback: just copy without processing
            dest = project_images_dir / img_filename
            shutil.copy2(source, dest)
            rel_path = f"../../assets/images/{project_slug_en.capitalize()}/{img_filename}"
            processed_images.append({
                'medium': rel_path,
                'full': rel_path
            })
            print(f"    Copied: {img_filename}")
    
    return processed_images

def generate_meta_description(metadata, sections, max_length=160):
    """
    Generate SEO meta description from project content.
    Prefers: about text > first paragraph > description metadata
    """
    # Try to find about text from sections
    for section in sections.get('content', []):
        if section['type'] == 'header' and 'about' in section.get('title', '').lower():
            if section.get('content'):
                # Get first paragraph, strip HTML tags
                first_para = section['content'][0].get('text', '')
                clean_text = re.sub(r'<[^>]+>', '', first_para)
                if len(clean_text) > max_length:
                    return clean_text[:max_length-3] + '...'
                return clean_text
        elif section['type'] == 'paragraph':
            # Use first regular paragraph
            clean_text = re.sub(r'<[^>]+>', '', section.get('text', ''))
            if len(clean_text) > max_length:
                return clean_text[:max_length-3] + '...'
            return clean_text
    
    # Fallback to metadata description
    if 'description' in metadata:
        desc = metadata['description']
        if len(desc) > max_length:
            return desc[:max_length-3] + '...'
        return desc
    
    # Last fallback: type and year
    return f"{metadata.get('type', 'Artwork')} by Viktor Dedek ({metadata.get('year', 'TBD')})"

def generate_structured_data(metadata, sections, project_slug, image_paths, language='en'):
    """
    Generate JSON-LD structured data for artwork and exhibitions.
    Returns JSON string ready for insertion into <script type="application/ld+json">
    """
    project_name = metadata.get('name-en', project_slug)
    if language == 'cz' and metadata.get('name-cz'):
        project_name = metadata['name-cz']
    project_url = f"https://viktordedek.com/{language}/projects/{project_slug}.html"
    
    # Base artwork data
    artwork_data = {
        "@context": "https://schema.org",
        "@type": "VisualArtwork",
        "name": project_name,
        "creator": {
            "@type": "Person",
            "name": "Viktor Dedek",
            "url": "https://viktordedek.com"
        },
        "dateCreated": str(metadata.get('year', '')),
        "artMedium": metadata.get('type', 'installation'),
        "url": project_url
    }
    
    # Add image if available
    if image_paths:
        hero_img = image_paths[0].get('full', image_paths[0].get('medium', ''))
        if hero_img.startswith('../../'):
            hero_img = 'https://viktordedek.com/' + hero_img[6:]  # Remove ../../
        artwork_data["image"] = hero_img
    
    # Add description
    if 'description' in metadata:
        artwork_data["description"] = metadata['description']
    
    # Add materials
    if 'materials' in metadata:
        artwork_data["material"] = metadata['materials']
    
    # Add exhibition events
    exhibitions = metadata.get('exhibitions_list', [])
    if exhibitions:
        events = []
        for exh in exhibitions:
            props = exh.get('properties', {})
            event = {
                "@type": "ExhibitionEvent",
                "name": exh['title']
            }
            
            if 'place' in props:
                event["location"] = {
                    "@type": "Place",
                    "name": props['place']
                }
                if 'town' in props:
                    event["location"]["address"] = {
                        "@type": "PostalAddress",
                        "addressLocality": props['town']
                    }
                    if 'country' in props:
                        event["location"]["address"]["addressCountry"] = props['country']
            
            if 'start' in props:
                event["startDate"] = props['start']
            if 'end' in props:
                event["endDate"] = props['end']
            
            events.append(event)
        
        if events:
            artwork_data["workPresented"] = events
    
    return json.dumps(artwork_data, indent=2, ensure_ascii=False)

def generate_project_from_template(md_file, template_content, project_slug, language='en', translations=None):
    """
    Generate HTML using template with language support.
    
    Args:
        md_file: Path to markdown file
        template_content: HTML template content
        project_slug: URL-friendly project slug
        language: Language code ('en' or 'cz')
        translations: Translations dict (loaded from JSON)
    """
    if translations is None:
        translations = load_translations()
    
    with open(md_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    metadata = parse_metadata(content)
    sections = extract_content_sections(content)
    
    # Skip if no year
    if 'year' not in metadata:
        return None, None
    
    # Get project info (Czech pages use the Czech name when there is one)
    project_name = metadata.get('name-en', md_file.stem)
    if language == 'cz' and metadata.get('name-cz'):
        project_name = metadata['name-cz']
    project_type = metadata.get('type', 'exhibition')
    
    # Always use English name for image folder (to avoid duplication between language versions)
    project_slug_en = slugify(metadata.get('name-en', md_file.stem))
    
    # Copy images to project folder and get new paths
    print(f"  Copying images...")
    image_paths = copy_images_to_project_folder(sections['images'], project_slug_en) if sections['images'] else []
    
    # Format type nicely - check exhibition-context first
    exhibition_context = metadata.get('exhibition-context', '').lower()
    if 'solo' in project_type or 'solo' in exhibition_context:
        type_display = 'Solo Exhibition'
    elif 'group' in project_type or 'group' in exhibition_context:
        type_display = 'Group Exhibition'
    else:
        type_display = project_type.title()
    
    # Build metadata chips (general work info only - NO exhibition details)
    metadata_chips = []
    
    # Helper function for translation
    def t(key, category='common'):
        return translate(key, language, translations, category)
    
    # Type - combine exhibition-context with type if needed
    if exhibition_context:
        if 'solo' in exhibition_context:
            combined_type = 'Solo Exhibition'
        elif 'group' in exhibition_context:
            combined_type = 'Group Exhibition'
        else:
            combined_type = project_type
    elif 'solo' in project_type:
        combined_type = 'Solo Exhibition'
    elif 'group' in project_type:
        combined_type = 'Group Exhibition'
    else:
        combined_type = project_type
    
    type_display_translated = translate_project_type(combined_type, language, translations)
    metadata_chips.append(f'<span class="metadata-chip">{t("type")}: {type_display_translated}</span>')
    
    # Year
    if 'year' in metadata:
        metadata_chips.append(f'<span class="metadata-chip">{t("year")}: {metadata["year"]}</span>')
    
    # Authors (if multiple)
    if 'author' in metadata:
        authors = [a.strip() for a in metadata['author'].split(',')]
        if len(authors) > 1:
            authors_text = ', '.join(authors)
            metadata_chips.append(f'<span class="metadata-chip">{t("authors")}: {authors_text}</span>')
    
    # Publication info (for texts/articles)
    if 'published-in' in metadata:
        metadata_chips.append(f'<span class="metadata-chip">{t("published_in")}: {metadata["published-in"]}</span>')
    if 'publisher' in metadata:
        metadata_chips.append(f'<span class="metadata-chip">{t("publisher")}: {metadata["publisher"]}</span>')
    
    # Materials (for installations/physical works)
    if 'materials' in metadata:
        metadata_chips.append(f'<span class="metadata-chip">{t("materials")}: {metadata["materials"]}</span>')
    elif 'description' in metadata and 'published-in' not in metadata:
        # Only use description as materials fallback if it's not a publication
        metadata_chips.append(f'<span class="metadata-chip">{t("materials")}: {metadata["description"]}</span>')
    
    # Duration
    if 'duration' in metadata:
        metadata_chips.append(f'<span class="metadata-chip">{t("duration")}: {metadata["duration"]}</span>')
    
    # Audio button (if audio-url-cz or audio-url-en exists)
    if 'audio-url-cz' in metadata:
        button_text = metadata.get('audio-url-cz-text', t("listen_to_audio_cz"))
        metadata_chips.append(f'<a href="{metadata["audio-url-cz"]}" target="_blank" class="metadata-chip metadata-chip-link"><span class="emoji-icon">🔊</span> {button_text} ↗</a>')
    if 'audio-url-en' in metadata:
        button_text = metadata.get('audio-url-en-text', t("listen_to_audio_en"))
        metadata_chips.append(f'<a href="{metadata["audio-url-en"]}" target="_blank" class="metadata-chip metadata-chip-link"><span class="emoji-icon">🔊</span> {button_text} ↗</a>')
    
    # Video button (if video exists)
    if 'video' in metadata and metadata['video']:
        button_text = metadata.get('video-text', t("watch_video"))
        metadata_chips.append(f'<a href="{metadata["video"]}" target="_blank" class="metadata-chip metadata-chip-link"><span class="emoji-icon">🎬</span> {button_text} ↗</a>')
    
    # PDF button (if pdf exists)
    if 'pdf' in metadata and metadata['pdf']:
        button_text = metadata.get('pdf-text', t("read_pdf"))
        metadata_chips.append(f'<a href="{metadata["pdf"]}" target="_blank" class="metadata-chip metadata-chip-link"><span class="emoji-icon">📄</span> {button_text} ↗</a>')
    
    # Combine all chips into one row
    metadata_html = f'''    <tr>
      <td class="content-cell">
        <div class="metadata-chips-container">
          {' '.join(metadata_chips)}
        </div>
      </td>
    </tr>
'''
    
    # EXHIBITIONS LIST - Generate as buttons with links (all in one cell)
    exhibitions_html = ''
    if 'exhibitions_list' in metadata and metadata['exhibitions_list']:
        exhibitions_html = f'''    <tr>
      <td class="content-cell">
        <h2 class="section-header">{t("exhibition_history")}</h2>
      </td>
    </tr>
    <tr>
      <td class="content-cell">
'''
        # Generate all buttons in one cell
        for exhibition in metadata['exhibitions_list']:
            title = exhibition['title']
            props = exhibition.get('properties', {})
            
            # Build exhibition info text
            info_parts = []
            if 'place' in props:
                info_parts.append(props['place'])
            if 'town' in props:
                info_parts.append(props['town'])
            if 'country' in props:
                info_parts.append(props['country'])
            
            info_text = f"{title}"
            if info_parts:
                info_text += f"<br>{', '.join(info_parts)}"
            
            # Add curator if present
            if 'curated-by' in props:
                info_text += f"<br>Curated by: {props['curated-by']}"
            
            # Add actors if present
            if 'actors' in props:
                info_text += f"<br>Actors: {props['actors']}"
            
            # Check for link
            link_url = None
            if 'link' in props:
                # Extract URL from markdown link [text](url)
                link_match = re.search(r'\[([^\]]+)\]\(([^\)]+)\)', props['link'])
                if link_match:
                    link_url = link_match.group(2)
                else:
                    link_url = props['link']
            
            # Generate button (no <tr>, just the element)
            if link_url:
                exhibitions_html += f'''        <a href="{link_url}" target="_blank" class="metadata-chip metadata-chip-link" style="display: block; text-align: left; padding: 12px 16px; margin: 8px 0;">
          {info_text} ↗
        </a>
'''
            else:
                exhibitions_html += f'''        <div class="metadata-chip" style="display: block; padding: 12px 16px; margin: 8px 0;">
          {info_text}
        </div>
'''
        
        # Close the cell
        exhibitions_html += '''      </td>
    </tr>
'''
    
    # CONTENT GENERATOR - Simple, preserves .md order
    content_html = ''
    last_was_paragraph = False
    
    for idx, item in enumerate(sections['content']):
        # Check if next item is spacer - if so, add extra padding to current item
        has_spacer_after = (idx + 1 < len(sections['content']) and 
                           sections['content'][idx + 1]['type'] == 'spacer')
        
        # Skip spacer items - they just signal to add padding to previous item
        if item['type'] == 'spacer':
            continue
        
        if item['type'] == 'header':
            # #### Section with optional collapsed
            section = item
            author = metadata.get('curated-by', '')
            
            # Generate header section HTML
            if section['collapsed']:
                if section['collapsed_type'] == 'read-more' and len(section['content']) > 1:
                    # First paragraph visible, rest collapsible
                    first_item = section['content'][0]
                    first_para_html = f'<div class="quote">{first_item["text"]}</div>' if first_item['is_quote'] else f'<div class="body-text">{first_item["text"]}</div>'
                    
                    # Build rest of paragraphs with proper separation
                    rest_html = ''
                    for item in section['content'][1:]:
                        if item['is_quote']:
                            rest_html += f'<div class="quote">{item["text"]}</div>'
                        else:
                            rest_html += f'<div class="body-text">{item["text"]}</div>'
                    
                    # Regular text style with read more tab at bottom
                    cell_class = "content-cell read-more-cell" + (" spacer-after" if has_spacer_after else "")
                    content_html += f'''
    <!-- {section['title']} (Read More) -->
    <tr>
      <td class="content-cell">
        <h2 class="section-header">{section['title']}</h2>
      </td>
    </tr>
    <tr>
      <td class="{cell_class}">
        {first_para_html}
        <details class="read-more-section">
          <summary class="read-more-tab">
            <svg class="read-more-borders" viewBox="0 0 100 25" preserveAspectRatio="none">
              <line x1="12" y1="0" x2="88" y2="0" stroke="white" stroke-width="2" />
              <line x1="12" y1="0" x2="0" y2="25" stroke="white" stroke-width="2" />
              <line x1="88" y1="0" x2="100" y2="25" stroke="#808080" stroke-width="2" />
            </svg>
            <span class="read-more-text"></span>
          </summary>
          <div class="read-more-hidden">
            {rest_html}
          </div>
        </details>
      </td>
    </tr>
'''
                else:
                    # Fully collapsible
                    full_html = ''
                    for item in section['content']:
                        if item['is_quote']:
                            full_html += f'<div class="quote">{item["text"]}</div>'
                        else:
                            full_html += f'<div class="body-text">{item["text"]}</div>'
                    
                    cell_class = "content-cell" + (" spacer-after" if has_spacer_after else "")
                    content_html += f'''
    <!-- {section['title']} (Fully Collapsible) -->
    <tr>
      <td class="{cell_class}">
        <details class="collapsible-section">
          <summary>{section['title']}</summary>
          {full_html}
        </details>
      </td>
    </tr>
'''
            else:
                # Not collapsed - regular display
                content_html += f'''
    <!-- {section['title']} -->
    <tr>
      <td class="content-cell">
        <h2 class="section-header">{section['title']}</h2>
      </td>
    </tr>
'''
                # Group consecutive quotes together, keep body-text separate
                i = 0
                while i < len(section['content']):
                    content_item = section['content'][i]
                    is_last = i == len(section['content']) - 1
                    cell_class = "content-cell" + (" spacer-after" if is_last and has_spacer_after else "")
                    
                    if content_item['is_quote']:
                        # Collect all consecutive quotes
                        quotes_html = ''
                        while i < len(section['content']) and section['content'][i]['is_quote']:
                            quote_text = section['content'][i]["text"]
                            quotes_html += f'<div class="quote">{quote_text}</div>'
                            i += 1
                        
                        # Update cell_class if we've reached the end
                        is_last = i >= len(section['content'])
                        cell_class = "content-cell" + (" spacer-after" if is_last and has_spacer_after else "")
                        
                        # Output all quotes in one <tr>
                        content_html += f'''    <tr>
      <td class="{cell_class}">
        {quotes_html}
      </td>
    </tr>
'''
                    else:
                        # Regular body text
                        content_html += f'''    <tr>
      <td class="{cell_class}">
        <div class="body-text">{content_item["text"]}</div>
      </td>
    </tr>
'''
                        i += 1
        
        elif item['type'] == 'paragraph':
            # Regular paragraph
            cell_class = "content-cell" + (" spacer-after" if has_spacer_after else "")
            content_html += f'''    <tr>
      <td class="{cell_class}">
        <div class="body-text">{item['text']}</div>
      </td>
    </tr>
'''
        
        elif item['type'] == 'quote':
            # Quote/excerpt
            cell_class = "content-cell" + (" spacer-after" if has_spacer_after else "")
            content_html += f'''    <tr>
      <td class="{cell_class}">
        <div class="quote">{item['text']}</div>
      </td>
    </tr>
'''
        
    
    # Images/Gallery section
    gallery_html = ''
    gallery_js_images = []
    
    if image_paths:
        # Hero image (first one) - use full size
        hero_img_data = image_paths[0]
        hero_img_path = hero_img_data.get('full', hero_img_data.get('medium', hero_img_data))
        # hero-scan:: <name> puts assets/sken/<name>.bin.gz over the hero (see assets/js/sken.js);
        # the hero photo is then only its still, so the lightbox holds the documentation photos alone
        hero_scan = (metadata.get('hero-scan') or '').strip()
        if not hero_scan:
            gallery_js_images.append(hero_img_path)
        
        # Documentation images (rest)
        if len(image_paths) > 1:
            gallery_html = f'''
    <!-- Documentation Gallery -->
    <tr>
      <td class="content-cell">
        <h2 class="section-header">{t("documentation")}</h2>
      </td>
    </tr>
'''
            for idx, original_img_filename in enumerate(sections['images'][1:], start=1):
                img_data = image_paths[idx]  # idx because first image is hero (idx 0)
                # Use full for both display and lightbox
                img_path_full = img_data.get('full', img_data.get('medium', img_data))
                gallery_js_images.append(img_path_full)
                
                # Check for group caption BEFORE this image
                if idx in sections['image_group_captions']:
                    group_caption = sections['image_group_captions'][idx]
                    gallery_html += f'''    <tr>
      <td class="content-cell">
        <div class="image-caption">{group_caption} ⤵</div>
      </td>
    </tr>
'''
                
                # Build title attribute for tooltip
                title_attr = ""
                if original_img_filename in sections['image_captions']:
                    caption_data = sections['image_captions'][original_img_filename]
                    if 'tooltip' in caption_data:
                        # Escape quotes for HTML attribute
                        tooltip_escaped = caption_data["tooltip"].replace('"', '&quot;')
                        title_attr = f' title="{tooltip_escaped}"'
                
                gallery_html += f'''    <tr class="project-cell visible">
      <td style="padding: 0 1px 1px 0;">
        <img src="{img_path_full}" alt="{project_name} {t("image_view")} {idx}"{title_attr} style="width: 100%; height: auto; display: block; cursor: pointer;" onclick="openGallery({idx - 1 if hero_scan else idx})">
'''
                
                # Add caption/link if exists (always with arrow ↪)
                if original_img_filename in sections['image_captions']:
                    caption_data = sections['image_captions'][original_img_filename]
                    caption_parts = []
                    
                    # Always start with arrow
                    if 'caption' in caption_data or 'link' in caption_data:
                        caption_parts.append('↪')
                    
                    # Add caption text (if any)
                    if 'caption' in caption_data:
                        caption_parts.append(f'<span>{caption_data["caption"]}</span>')
                    
                    # Add link (if exists)
                    if 'link' in caption_data:
                        link_slug = slugify(caption_data['link'])
                        caption_parts.append(f'<a href="{link_slug}.html">{caption_data["link"]}</a>')
                    
                    if len(caption_parts) > 1:  # More than just the arrow
                        caption_html = ' '.join(caption_parts)
                        gallery_html += f'''        <div class="image-caption">{caption_html}</div>
'''
                
                gallery_html += '''      </td>
    </tr>
'''
    
    # Related projects (manual or auto-generated)
    related_html = ''
    
    if 'related-projects' in metadata:
        # Manual curation - use specified projects
        related_list = [r.strip() for r in metadata['related-projects'].split(',')]
        related_html = f'''
  <!-- Related Projects Table -->
  <table class="projects-table" cellspacing="1" cellpadding="0">
    <tr>
      <td class="content-cell">
        <h2 class="section-header">{t("related_projects")}</h2>
      </td>
    </tr>
'''
        for rel_name in related_list:
            rel_slug = slugify(rel_name)
            # Try to get year from metadata (if available)
            related_html += f'''    <tr>
      <td class="content-cell">
        <a href="{rel_slug}.html" class="related-project">
          <span class="project-title">{rel_name}</span>
          <span class="project-year">TBD</span>
        </a>
      </td>
    </tr>
'''
        related_html += '  </table>\n'
    else:
        # Auto-similarity - find related projects by tags
        try:
            master_tags = load_json(MASTER_TAGS_FILE)
            all_projects = get_all_project_metadata()
            
            if master_tags and all_projects:
                related_projects = find_related_projects(metadata, all_projects, master_tags, max_results=3)
                
                if related_projects:
                    related_html = f'''
  <!-- Related Projects Table (Auto-generated) -->
  <table class="projects-table" cellspacing="1" cellpadding="0">
    <tr>
      <td class="content-cell">
        <h2 class="section-header">{t("related_projects")}</h2>
      </td>
    </tr>
'''
                    for rel_proj in related_projects:
                        matching_tags_str = ', '.join(rel_proj['matching_tags'][:3]) if rel_proj['matching_tags'] else ''
                        related_html += f'''    <tr>
      <td class="content-cell">
        <a href="{rel_proj['slug']}.html" class="related-project">
          <span class="project-title">{rel_proj['name']}</span>
          <span class="project-year">{rel_proj['year']}</span>
        </a>'''
                        if matching_tags_str:
                            related_html += f'''
        <div class="similarity-tags">{matching_tags_str}</div>'''
                        related_html += '''
      </td>
    </tr>
'''
                    related_html += '  </table>\n'
        except Exception as e:
            print(f"  Warning: Could not generate related projects: {e}")
            # Continue without related projects
    
    # Replace content in template
    html = template_content
    
    # ============================================================================
    # LANGUAGE & LOCALIZATION (Do this FIRST)
    # ============================================================================
    
    # Set HTML lang attribute
    html_lang = translations.get(language, {}).get('html_lang', language)
    html = re.sub(r'<html lang="[^"]*">', f'<html lang="{html_lang}">', html)
    
    # ============================================================================
    # SEO META TAGS & STRUCTURED DATA
    # ============================================================================
    
    # Generate meta description
    meta_description = generate_meta_description(metadata, sections)
    
    # Generate keywords from tags
    project_tags = extract_tags_from_metadata(metadata)
    # Base keywords that appear on all project pages
    base_keywords = ["Viktor Dedek", "contemporary art", "artistic research"]
    
    if project_tags:
        # Use project-specific tags + base keywords
        tag_keywords = [tag.lstrip('#') for tag in project_tags]
        keywords = ', '.join(tag_keywords + base_keywords)
    else:
        # Fallback if no tags
        keywords = ', '.join([project_type, "installation art", "new media"] + base_keywords)
    
    # Get hero image URL for Open Graph
    hero_image_url = "https://viktordedek.com/assets/images/default-preview.jpg"  # Fallback
    if image_paths:
        hero_img = image_paths[0].get('full', image_paths[0].get('medium', ''))
        if hero_img.startswith('../../'):
            hero_image_url = 'https://viktordedek.com/' + hero_img[6:]  # Remove ../../
    
    # Project canonical URL (use correct language folder)
    lang_folder = 'cz' if language == 'cz' else 'en'
    project_url = f"https://viktordedek.com/{lang_folder}/projects/{project_slug}.html"
    
    # Generate structured data (JSON-LD)
    structured_data = generate_structured_data(metadata, sections, project_slug, image_paths, language=language)
    
    # Replace SEO placeholders in template
    html = html.replace('PROJECT_DESCRIPTION', meta_description)
    html = html.replace('PROJECT_KEYWORDS', keywords)
    html = html.replace('PROJECT_IMAGE_URL', hero_image_url)
    html = html.replace('PROJECT_URL', project_url)
    html = html.replace('STRUCTURED_DATA_JSON', structured_data)
    
    # Update Open Graph and Twitter titles
    og_title = f'{project_name} - Viktor Dedek'
    html = re.sub(
        r'<meta property="og:title" content="[^"]*">',
        f'<meta property="og:title" content="{og_title}">',
        html
    )
    html = re.sub(
        r'<meta name="twitter:title" content="[^"]*">',
        f'<meta name="twitter:title" content="{og_title}">',
        html
    )
    
    # Replace title
    html = re.sub(r'<title>.*?</title>', f'<title>{project_name} - Viktor Dedek</title>', html)
    
    # Replace h1.project-title text (template already has h1)
    html = re.sub(
        r'(<h1 class="project-title">)▓ [^<]+(</h1>)',
        rf'\1▓ {project_name}\2',
        html
    )
    
    # Replace hero image
    if image_paths:
        hero_img_data = image_paths[0]
        # Use full size for hero image
        hero_img_path = hero_img_data.get('full', hero_img_data.get('medium', hero_img_data))
        
        # Check for tooltip on hero image
        hero_title_attr = ""
        if sections['images'] and sections['images'][0] in sections['image_captions']:
            hero_caption_data = sections['image_captions'][sections['images'][0]]
            if 'tooltip' in hero_caption_data:
                # Escape quotes for HTML attribute
                tooltip_escaped = hero_caption_data["tooltip"].replace('"', '&quot;')
                hero_title_attr = f' title="{tooltip_escaped}"'
        
        html = re.sub(
            r'<img src="[^"]*" alt="[^"]*hero image"[^>]*>',
            f'<img src="{hero_img_path}" alt="{project_name} {t("hero_image")}"{hero_title_attr} style="width: 100%; height: auto; display: block;">',
            html
        )
        hero_scan = (metadata.get('hero-scan') or '').strip()
        if hero_scan:
            html = html.replace('<div class="hero-image" style="margin: 0; padding: 0;" onclick="openGallery(0)">',
                                '<div class="hero-image has-scan" style="margin: 0; padding: 0;">', 1)
            html = re.sub(r'(<div class="hero-image has-scan"[^>]*>\s*<img [^>]*>)',
                          lambda m: m.group(1) + f'\n          <canvas class="hero-scan" data-src="../../assets/sken/{hero_scan}.bin.gz" aria-hidden="true"></canvas>',
                          html, count=1)
            html = html.replace('<script src="../../assets/js/work.js"></script>',
                                '<script src="../../assets/js/sken.js" defer></script>\n  <script src="../../assets/js/work.js"></script>', 1)
    
    # Replace metadata section
    # Match from <!-- Project Info --> to the closing </tr> of metadata-chips-container
    metadata_pattern = r'(<!-- Project Info -->\s*\n\s*<tr>.*?metadata-chips-container.*?</tr>)'
    html = re.sub(
        metadata_pattern,
        '<!-- Project Info -->\n    \n' + metadata_html,
        html,
        flags=re.DOTALL
    )
    
    # Replace all content sections
    # First, remove any old exhibitions text block (between metadata and curatorial/documentation)
    # This removes lines like: <tr><td class="content-cell"><div class="body-text">Sep-Nov 2023: ...</div></td></tr>
    html = re.sub(
        r'(metadata-chips-container.*?</tr>\s*</tr>)\s*<tr>\s*<td class="content-cell">\s*<div class="body-text">[^<]*Exhibition[^<]*</div>\s*</td>\s*</tr>\s*',
        r'\1\n',
        html,
        flags=re.DOTALL
    )
    
    # Then replace all content (Curatorial, Body, Audio, Quotes, etc.) with single content_html
    # Match any curatorial comment variant
    content_pattern = r'<!--\s*Curatorial[^>]*-->.*?(?=<!-- Documentation)'
    # Prepend exhibitions_html to content_html
    full_content = exhibitions_html + content_html
    if full_content:
        html = re.sub(content_pattern, full_content + '\n    ', html, flags=re.DOTALL)
    else:
        html = re.sub(content_pattern, '', html, flags=re.DOTALL)
    
    # Replace gallery section
    gallery_pattern = r'(<!-- Documentation Gallery -->.*?</tr>\s*)((?:<tr class="project-cell visible">.*?</tr>\s*)+)'
    if gallery_html:
        html = re.sub(gallery_pattern, gallery_html + '\n  ', html, flags=re.DOTALL)
    
    # Replace gallery images in JavaScript
    if gallery_js_images:
        images_js = ',\n      '.join([f'"{img}"' for img in gallery_js_images])
        html = re.sub(
            r'const galleryImages = \[(.*?)\];',
            f'const galleryImages = [\n      {images_js}\n    ];',
            html,
            flags=re.DOTALL
        )
        
        # Update counter
        html = re.sub(
            r'<span id="galleryCounter">.*?</span>',
            f'<span id="galleryCounter">1 / {len(gallery_js_images)}</span>',
            html
        )
    
    # Replace related projects section
    if related_html:
        related_pattern = r'<!-- Related Projects Table -->.*?</table>'
        html = re.sub(related_pattern, related_html, html, flags=re.DOTALL)
    
    return html, metadata

def map_project_to_filters(metadata: Dict, master_tags: Dict) -> List[str]:
    """
    Map project metadata to work.html filter categories.
    Uses filter_mapping from master_tags.json
    
    Returns: list of filter categories (e.g., ['selected', 'solo', 'audio'])
    """
    filters = []
    filter_mapping = master_tags.get('filter_mapping', {}).get('filters', {})
    
    for filter_name, mapping in filter_mapping.items():
        metadata_key = mapping.get('metadata_key')
        
        if metadata_key == 'featured':
            # Check for featured: yes
            if metadata.get('featured', '').lower() == 'yes':
                filters.append(filter_name)
        
        elif metadata_key == 'type':
            # Check if type OR exhibition-context contains the filter value
            type_value = metadata.get('type', '').lower()
            exhibition_context = metadata.get('exhibition-context', '').lower()
            filter_value = mapping.get('metadata_value', '').lower()
            if filter_value in type_value or filter_value in exhibition_context:
                filters.append(filter_name)
        
        elif metadata_key == 'series':
            # Check series metadata
            series_value = metadata.get('series', '').lower()
            filter_value = mapping.get('metadata_value', '').lower()
            if series_value == filter_value:
                filters.append(filter_name)
        
        elif metadata_key == 'tag':
            # Check if project has this tag
            tag_value = mapping.get('tag_value')
            if tag_value:
                project_tags = extract_tags_from_metadata(metadata)
                if f"#{tag_value}" in project_tags:
                    filters.append(filter_name)
    
    return filters

def _rotated_overview(versions: Dict, folder: Path, base: str, degrees: float) -> Dict:
    """Straightened copy of a gallery image for the work list (positive degrees = to the left,
    counter-clockwise), cropped inside so no corners show. Written to <folder>/overview/<size>/."""
    import math
    from PIL import Image
    out = {}
    for size in ('full', 'medium'):
        src_rel = versions.get(size, '')
        src = Path(os.path.normpath(Path(EN_DIR / 'projects') / src_rel))
        # the angle is part of the name, so changing overview-rotate:: makes a new file
        dest = folder / 'overview' / size / f"{base}-overview-r{degrees:g}-{size}.jpg"
        if not (dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime):
            dest.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(src) as im:
                w, h = im.size
                turned = im.convert('RGB').rotate(degrees, resample=Image.BICUBIC, expand=False)
                t = math.radians(abs(degrees))
                dx = math.ceil(h * math.sin(t) / 2) + 1
                dy = math.ceil(w * math.sin(t) / 2) + 1
                turned.crop((dx, dy, w - dx, h - dy)).save(dest, 'JPEG', quality=88, optimize=True, progressive=True)
        out[size] = f"../../assets/images/{folder.name}/overview/{size}/{dest.name}"
    return out


def get_project_overview_image(html_file: Path, metadata: Dict, project_slug: str) -> Optional[str]:
    """
    Image for the project's row on the work page, relative to en/work.html.

    By default it is the hero image of the published project page. In the project's
    Logseq page, `overview-image:: N` uses gallery image N instead (N counts the hero
    as 1, in page order) and `overview-rotate:: D` straightens it by D degrees
    (positive = to the left).
    """
    pick = None
    wanted = str(metadata.get('overview-image', '')).strip()
    if wanted.isdigit():
        folder = IMAGES_DIR / project_slug.capitalize()
        versions = find_generated_image_versions(folder, project_slug, int(wanted))
        if versions:
            rotate = str(metadata.get('overview-rotate', '')).strip()
            if rotate and float(rotate) != 0 and not versions['full'].lower().endswith('.gif'):
                versions = _rotated_overview(versions, folder, f"{project_slug}-{wanted}", float(rotate))
            pick = versions.get('full') or versions.get('medium')
        else:
            print(f"  ⚠ overview-image:: {wanted} not found for {project_slug}, using the hero image")
    if not pick:
        page = html_file.read_text(encoding='utf-8')
        hero = re.search(r'<div class="hero-image[^"]*"[^>]*>\s*<img src="([^"]+)"', page)
        if hero:
            pick = hero.group(1)
    if not pick:
        return get_project_preview_image(project_slug)
    # paths in project pages are relative to <lang>/projects/, the work page is one level up
    return pick[3:] if pick.startswith('../../') else pick


def get_project_preview_image(project_slug: str) -> Optional[str]:
    """
    Find preview/hero image for a project.
    Prefers thumbnail or medium, falls back to full.
    Returns relative path from en/work.html perspective or None
    """
    # Try various image folders
    image_folders = [
        IMAGES_DIR / project_slug.capitalize(),
        IMAGES_DIR / project_slug,
        IMAGES_DIR / project_slug.title()
    ]
    
    for folder in image_folders:
        if not folder.exists():
            continue
        
        # Prefer thumbnail or medium for preview
        for subfolder in ['thumbnail', 'medium', 'full']:
            subfolder_path = folder / subfolder
            if subfolder_path.exists():
                for ext in ['*.jpg', '*.jpeg', '*.png', '*.gif']:
                    images = sorted(subfolder_path.glob(ext))
                    if images:
                        # Return relative path from en/work.html
                        return f"../assets/images/{folder.name}/{subfolder}/{images[0].name}"
        
        # Fallback: try direct folder (no subfolder structure)
        for ext in ['*.jpg', '*.jpeg', '*.png', '*.gif']:
            images = sorted(folder.glob(ext))
            if images:
                return f"../assets/images/{folder.name}/{images[0].name}"
    
    return None

def _page_lastmod(page: str) -> Optional[str]:
    """
    Date the page last changed, for <lastmod>: today if it has uncommitted changes,
    otherwise the date of the last commit that touched it. None outside a git checkout.
    """
    import subprocess
    try:
        dirty = subprocess.run(['git', 'status', '--porcelain', '--', page], capture_output=True, text=True, check=True).stdout.strip()
        if dirty:
            return datetime.now().strftime('%Y-%m-%d')
        committed = subprocess.run(['git', 'log', '-1', '--format=%cs', '--', page], capture_output=True, text=True, check=True).stdout.strip()
        return committed or None
    except Exception:
        return None

def generate_sitemap():
    """
    Generate sitemap.xml with all pages on the website.
    Includes homepage, main pages, and all project pages.
    Returns True on success, False on failure.
    """
    print("=" * 60)
    print("Generating sitemap.xml")
    print("=" * 60)
    print()
    
    base_url = "https://viktordedek.com"
    sitemap_entries = []
    
    # 1. Homepage (highest priority)
    sitemap_entries.append({
        'loc': f"{base_url}/",
        'priority': '1.0',
        'changefreq': 'monthly'
    })
    
    # 2. Main pages
    main_pages = [
        ('en/work.html', '0.9', 'weekly'),
        ('en/about.html', '0.8', 'monthly'),
        ('en/progress.html', '0.6', 'monthly'),
    ]
    
    for page, priority, freq in main_pages:
        page_path = Path(page)
        if page in SEO_NOINDEX_PAGES:
            continue
        if page_path.exists():
            sitemap_entries.append({
                'loc': f"{base_url}/{page}",
                'priority': priority,
                'changefreq': freq
            })
            print(f"  ✓ Added: {page}")
    
    # 3. Project pages (auto-detect all HTML files in en/projects/)
    project_files = list(PROJECTS_DIR.glob('*.html'))
    project_files = [f for f in project_files if f.name != 'template.html']
    
    # Load master tags to determine featured projects
    master_tags = load_json(MASTER_TAGS_FILE)
    
    for html_file in sorted(project_files):
        # Try to find corresponding .md file to check if featured
        html_slug = html_file.stem
        is_featured = False
        
        for potential_md in LOGSEQ_DIR.glob('*.md'):
            if potential_md.stem.startswith('_'):
                continue
            potential_slug = slugify(urllib.parse.unquote(potential_md.stem))
            if potential_slug == html_slug:
                try:
                    with open(potential_md, 'r', encoding='utf-8') as f:
                        content = f.read()
                    metadata = parse_metadata(content)
                    is_featured = metadata.get('featured', '').lower() == 'yes'
                except:
                    pass
                break
        
        # Featured projects get higher priority
        priority = '0.9' if is_featured else '0.7'
        
        sitemap_entries.append({
            'loc': f"{base_url}/en/projects/{html_file.name}",
            'priority': priority,
            'changefreq': 'monthly'
        })
        print(f"  ✓ Added: en/projects/{html_file.name} (priority: {priority})")
    
    # 4. Czech pages, plus hreflang alternates for pages that exist in both languages
    page_pairs = list(I18N_STATIC_PAIRS)
    page_pairs += [(f"en/projects/{p['en_slug']}.html", f"cz/projects/{p['cz_slug']}.html") for p in get_language_pairs()]
    alternates = {}
    en_for_cz = {}
    for en_page, cz_page in page_pairs:
        if Path(en_page).exists() and Path(cz_page).exists() and not {en_page, cz_page} & SEO_NOINDEX_PAGES:
            pair_urls = (f"{base_url}/{en_page}", f"{base_url}/{cz_page}")
            alternates[pair_urls[0]] = alternates[pair_urls[1]] = pair_urls
            en_for_cz[pair_urls[1]] = pair_urls[0]
    en_priority = {e['loc']: (e['priority'], e['changefreq']) for e in sitemap_entries}
    
    cz_pages = [str(Path(cz)) for _, cz in I18N_STATIC_PAIRS]
    cz_pages += [str(f) for f in sorted((CZ_DIR / 'projects').glob('*.html'))]
    cz_count = 0
    for page in cz_pages:
        if not Path(page).exists() or page in SEO_NOINDEX_PAGES:
            continue
        loc = f"{base_url}/{page}"
        priority, freq = en_priority.get(en_for_cz.get(loc), ('0.7', 'monthly'))
        sitemap_entries.append({'loc': loc, 'priority': priority, 'changefreq': freq})
        cz_count += 1
        print(f"  ✓ Added: {page} (priority: {priority})")
    
    # Generate XML
    xml_content = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml_content += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
    
    for entry in sitemap_entries:
        xml_content += '  <url>\n'
        xml_content += f'    <loc>{entry["loc"]}</loc>\n'
        if entry['loc'] in alternates:
            en_url, cz_url = alternates[entry['loc']]
            xml_content += f'    <xhtml:link rel="alternate" hreflang="en" href="{en_url}"/>\n'
            xml_content += f'    <xhtml:link rel="alternate" hreflang="cs" href="{cz_url}"/>\n'
            xml_content += f'    <xhtml:link rel="alternate" hreflang="x-default" href="{en_url}"/>\n'
        lastmod = _page_lastmod('index.html' if entry['loc'] == f"{base_url}/" else entry['loc'][len(base_url) + 1:])
        if lastmod:
            xml_content += f'    <lastmod>{lastmod}</lastmod>\n'
        xml_content += f'    <changefreq>{entry["changefreq"]}</changefreq>\n'
        xml_content += f'    <priority>{entry["priority"]}</priority>\n'
        xml_content += '  </url>\n'
    
    xml_content += '</urlset>\n'
    
    # Write sitemap.xml to root directory
    sitemap_file = Path('sitemap.xml')
    with open(sitemap_file, 'w', encoding='utf-8') as f:
        f.write(xml_content)
    
    print()
    print("=" * 60)
    print(f"✅ SUCCESS! Generated: {sitemap_file}")
    print("=" * 60)
    print()
    print(f"  Total URLs: {len(sitemap_entries)}")
    print(f"  Homepage: 1")
    print(f"  Main pages: {len(main_pages)}")
    print(f"  Project pages: {len(project_files)}")
    print(f"  Czech pages: {cz_count}")
    print()
    print("💡 Don't forget to:")
    print("   1. Add sitemap.xml to your robots.txt")
    print("   2. Submit sitemap to Google Search Console")
    print()
    
    return True

def generate_work_html():
    """
    Generate work.html from PUBLISHED project HTML files.
    Only includes projects that have generated HTML in en/projects/.
    Reads metadata from corresponding .md files.
    """
    print("=" * 60)
    print("Generating work.html from published projects")
    print("=" * 60)
    print()
    
    # Load master tags for filter mapping
    master_tags = load_json(MASTER_TAGS_FILE)
    if not master_tags:
        print("❌ ERROR: Master tags not found")
        return False
    
    # Find all HTML files in en/projects/ (these are the published ones)
    html_files = list(PROJECTS_DIR.glob('*.html'))
    
    # Filter out template.html
    html_files = [f for f in html_files if f.name != 'template.html']
    
    if not html_files:
        print("❌ ERROR: No project HTML files found in en/projects/")
        return False
    
    print(f"✓ Found {len(html_files)} published project HTML files")
    print()
    
    # Build project data with filter categories
    projects_data = []
    skipped_projects = []
    
    for html_file in html_files:
        # Try to find corresponding .md file
        # HTML filename might be slugified, so we need to search
        html_slug = html_file.stem
        
        # Try to find matching .md file by comparing slugs
        md_file = None
        for potential_md in LOGSEQ_DIR.glob('*.md'):
            if potential_md.stem.startswith('_'):
                continue
            potential_slug = slugify(urllib.parse.unquote(potential_md.stem))
            if potential_slug == html_slug:
                md_file = potential_md
                break
        
        if not md_file:
            print(f"  ⚠ Skipped {html_file.name} - no matching .md file found")
            skipped_projects.append(html_file.name)
            continue
        
        # Load metadata from .md file
        try:
            with open(md_file, 'r', encoding='utf-8') as f:
                content = f.read()
            metadata = parse_metadata(content)
        except Exception as e:
            print(f"  ⚠ Skipped {html_file.name} - error reading metadata: {e}")
            skipped_projects.append(html_file.name)
            continue
        
        # Skip if no year (shouldn't happen for published projects, but check anyway)
        if 'year' not in metadata:
            print(f"  ⚠ Skipped {html_file.name} - no year metadata")
            skipped_projects.append(html_file.name)
            continue
        # Decode URL-encoded characters in project name
        project_name_raw = metadata.get('name-en', md_file.stem)
        project_name = urllib.parse.unquote(project_name_raw)
        project_slug = slugify(project_name)
        
        # Clean up year (remove trailing commas, spaces)
        year_raw = metadata.get('year', 'TBD')
        year = str(year_raw).strip().rstrip(',').strip()
        
        project_type = metadata.get('type', 'exhibition')
        
        # Map to filter categories
        filters = map_project_to_filters(metadata, master_tags)
        
        # Format type display - build from all type components
        project_type_lower = project_type.lower()
        exhibition_context = metadata.get('exhibition-context', '').lower()
        
        # Parse all types from type:: field
        type_parts = [t.strip() for t in project_type.split(',')]
        
        # Check exhibition context
        has_solo = 'solo' in exhibition_context
        has_group = 'group' in exhibition_context
        
        # Build display string
        display_parts = []
        
        # Add exhibition context
        if has_solo and has_group:
            display_parts.append('Solo & Group Exhibition')
        elif has_solo:
            display_parts.append('Solo Exhibition')
        elif has_group:
            display_parts.append('Group Exhibition')
        
        # Add all other types from type:: field
        for part in type_parts:
            part_lower = part.lower()
            # Skip exhibition context types (already handled above)
            if part_lower in ['solo', 'group', 'exhibition']:
                continue
            # Capitalize and add
            display_parts.append(part.capitalize())
        
        # Join with comma
        type_display = ', '.join(display_parts) if display_parts else 'Project'
        
        # Image for the work list: the page's hero, or overview-image:: if set
        preview_image = get_project_overview_image(html_file, metadata, project_slug)
        
        # Determine symbol class
        symbol_class = 'solo' if 'solo' in filters else 'group'
        
        projects_data.append({
            'name': project_name,
            'slug': project_slug,
            'year': year,
            'type_display': type_display,
            'filters': filters,
            'preview_image': preview_image,
            'scan': (metadata.get('hero-scan') or '').strip(),
            'symbol_class': symbol_class
        })
        
        print(f"  ✓ {project_name} ({year}) → filters: {', '.join(filters) if filters else 'none'}")
    
    if skipped_projects:
        print()
        print(f"⚠ Skipped {len(skipped_projects)} HTML files without matching .md files")
    
    print()
    print(f"✓ Successfully processed {len(projects_data)} projects")
    print()
    
    # Sort by year (descending), then by name (ascending) for projects in same year
    # This ensures Episode II comes before Episode I, and newer projects come first
    projects_data.sort(key=lambda x: (str(x['year']), x['name']), reverse=True)
    
    # Group by year
    years = {}
    for proj in projects_data:
        year = proj['year']
        if year not in years:
            years[year] = []
        years[year].append(proj)
    
    # Generate HTML content
    projects_html = ''
    
    for year in sorted(years.keys(), reverse=True):
        projects_html += f'''    <!-- {year} -->
    <tr>
      <td class="year-cell">> {year}</td>
    </tr>
'''
        for proj in years[year]:
            filters_str = ' '.join(proj['filters'])
            
            # Build preview image HTML
            preview_html = ''
            if proj['preview_image']:
                scan_html = (f'''
                <canvas class="hero-scan" data-src="../assets/sken/{proj['scan']}.bin.gz" aria-hidden="true"></canvas>'''
                             if proj.get('scan') else '')
                preview_html = f'''              <div class="project-preview{' has-scan' if scan_html else ''}">
                <img src="{proj['preview_image']}" alt="{proj['name']} preview">{scan_html}
              </div>
'''
            
            projects_html += f'''    <tr class="project-cell visible" data-categories="{filters_str}">
      <td>
        <div class="project-content">
          <a href="projects/{proj['slug']}.html" class="project-link">
            <div class="project-info">
              <div class="project-header">
                <div class="project-title-line">
                  <span class="project-symbol {proj['symbol_class']}">▓</span>
                  <span class="project-title-text">{proj['name']}</span>
                </div>
                <div class="project-meta">{proj['type_display']}</div>
              </div>
{preview_html}            </div>
          </a>
        </div>
      </td>
    </tr>
'''
    
    # Read template (use current work.html as template)
    work_template_file = EN_DIR / 'work.html'
    if not work_template_file.exists():
        print(f"❌ ERROR: work.html template not found: {work_template_file}")
        return False
    
    with open(work_template_file, 'r', encoding='utf-8') as f:
        html = f.read()
    
    # Replace projects table content
    # Match from first year cell to end of projects-table
    pattern = r'(<table class="projects-table"[^>]*>).*?(</table>)'
    replacement = r'\1\n' + projects_html + r'  \2'
    
    html = re.sub(pattern, replacement, html, flags=re.DOTALL)
    # the scan viewer, when a project shows its scan in the list
    html = html.replace('  <script src="../assets/js/sken.js" defer></script>\n', '')
    if any(p.get('scan') for p in projects_data):
        html = html.replace('<script src="../assets/js/work.js"></script>',
                            '<script src="../assets/js/sken.js" defer></script>\n  <script src="../assets/js/work.js"></script>', 1)
    
    # Write output
    output_file = EN_DIR / 'work.html'
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html)
    
    print()
    print("=" * 60)
    print(f"✅ SUCCESS! Generated: {output_file}")
    print("=" * 60)
    print()
    print(f"  Total projects: {len(projects_data)}")
    print(f"  Years covered: {', '.join(str(y) for y in sorted(years.keys(), reverse=True))}")
    print()
    
    # Czech work page, language switcher and hreflang on all pages
    build_i18n()
    print()
    build_seo()
    print()
    
    # Automatically generate sitemap after work.html
    print("Updating sitemap...")
    print()
    generate_sitemap()
    
    return True

# ============================================================================
# CZ / EN LANGUAGE VERSIONS (switcher, hreflang, cz/work.html, related links)
# ============================================================================
# Run after building project pages: `python build_smart.py --i18n`
# (--build-work and single-project builds run it automatically).
# Every change is wrapped in <!-- i18n:... --> markers, so running it again
# replaces the previous output instead of duplicating it.

SITE_URL = "https://viktordedek.com"

# Static pages that exist in both languages (relative to repo root)
I18N_STATIC_PAIRS = [
    ('en/work.html', 'cz/work.html'),
    ('en/about.html', 'cz/about.html'),
    ('en/progress.html', 'cz/progress.html'),
]

def get_language_pairs() -> List[Dict]:
    """
    Pair every published EN project page with its CZ counterpart.
    X.md + X___CZ.md form a pair; EN slug comes from name-en, CZ slug from name-cz.
    Returns list of dicts: en_slug, cz_slug, en_name, cz_name (only pages that exist).
    """
    pairs = []
    for cz_md in sorted(LOGSEQ_DIR.glob('*___CZ.md')):
        en_md = cz_md.with_name(cz_md.name.replace('___CZ.md', '.md'))
        if not en_md.exists():
            continue
        en_meta = parse_metadata(en_md.read_text(encoding='utf-8'))
        cz_meta = parse_metadata(cz_md.read_text(encoding='utf-8'))
        en_name = urllib.parse.unquote(en_meta.get('name-en', en_md.stem))
        cz_name = cz_meta.get('name-cz') or cz_meta.get('name-en') or en_name
        en_slug = slugify(en_name)
        cz_slug = slugify(cz_name)
        if (PROJECTS_DIR / f"{en_slug}.html").exists() and (CZ_DIR / 'projects' / f"{cz_slug}.html").exists():
            pairs.append({'en_slug': en_slug, 'cz_slug': cz_slug, 'en_name': en_name, 'cz_name': cz_name})
    return pairs

def translate_type_display(type_display: str, translations: Dict) -> str:
    """'Group Exhibition, Installation' -> 'Skupinová výstava, instalace'"""
    parts = []
    for part in [p.strip() for p in type_display.split(',') if p.strip()]:
        key = re.sub(r'\s+', '_', part.lower())
        parts.append(translations.get('cz', {}).get('project_types', {}).get(key, part.lower()))
    result = ', '.join(parts)
    return result[:1].upper() + result[1:]

def _strip_i18n_blocks(html: str) -> str:
    return re.sub(r'\n?[ \t]*<!-- i18n:(\w+) -->.*?<!-- /i18n:\1 -->', '', html, flags=re.DOTALL)

def _set_alternates(html: str, en_path: str, cz_path: str) -> str:
    block = (
        '  <!-- i18n:alternate -->\n'
        f'  <link rel="alternate" hreflang="en" href="{SITE_URL}/{en_path}">\n'
        f'  <link rel="alternate" hreflang="cs" href="{SITE_URL}/{cz_path}">\n'
        f'  <link rel="alternate" hreflang="x-default" href="{SITE_URL}/{en_path}">\n'
        '  <!-- /i18n:alternate -->'
    )
    match = re.search(r'^[ \t]*<link rel="canonical"[^>]*>[ \t]*$', html, flags=re.MULTILINE)
    if match:
        return html[:match.end()] + '\n' + block + html[match.end():]
    return html.replace('</head>', block + '\n</head>', 1)

def _set_switch(html: str, href: str, target_lang: str, translations: Dict) -> str:
    """Language switch: a small button in the top-right corner of the page, outside the nav menu."""
    site = translations.get(target_lang, {}).get('site', {})
    label = site.get('switch_label', target_lang.upper())
    title = site.get('switch_title', label)
    hreflang = 'cs' if target_lang == 'cz' else 'en'
    link = (
        '\n  <!-- i18n:switch -->\n'
        f'  <a href="{href}" class="lang-switch" hreflang="{hreflang}" lang="{hreflang}" title="{title}">{label}</a>\n'
        '  <!-- /i18n:switch -->'
    )
    return re.sub(r'(<body[^>]*>)', lambda m: m.group(1) + link, html, count=1)

def _rel(target: str, page: str) -> str:
    return os.path.relpath(target, start=str(Path(page).parent)).replace(os.sep, '/')

RELATED_ROW = re.compile(
    r'\n?[ \t]*<tr>\s*<td class="content-cell">\s*<a href="([^"]+)" class="related-project">\s*'
    r'<span class="project-title">([^<]*)</span>.*?</tr>', re.DOTALL)

def _drop_dead_related(html: str, page: str) -> str:
    """Remove related-project rows whose target page does not exist (unpublished projects)."""
    def keep(m):
        target = (Path(page).parent / m.group(1)).resolve()
        return m.group(0) if target.exists() else ''
    return RELATED_ROW.sub(keep, html)

def _sync_cz_project(cz_html: str, en_html: str, by_en: Dict, translations: Dict) -> str:
    """Make a CZ project page match its EN counterpart: same type chip, same (curated) related projects."""
    en_type = re.search(r'<span class="metadata-chip">Type: ([^<]*)</span>', en_html)
    if en_type:
        cz_type = translate_type_display(en_type.group(1), translations)
        cz_html = re.sub(r'(<span class="metadata-chip">Typ: )[^<]*(</span>)',
                         lambda m: m.group(1) + cz_type + m.group(2), cz_html, count=1)

    def to_cz(m):
        row, href = m.group(0), m.group(1)
        slug = href[:-5] if href.endswith('.html') and '/' not in href else None
        if slug and slug in by_en:
            pair = by_en[slug]
            row = row.replace(f'href="{href}"', f'href="{pair["cz_slug"]}.html"', 1)
            row = row.replace(f'<span class="project-title">{m.group(2)}</span>',
                              f'<span class="project-title">{pair["cz_name"]}</span>', 1)
        elif slug:
            row = row.replace(f'href="{href}"', f'href="../../en/projects/{href}" hreflang="en"', 1)
        return row

    en_rows = [to_cz(m) for m in RELATED_ROW.finditer(en_html)]
    cz_rows = list(RELATED_ROW.finditer(cz_html))
    if en_rows and cz_rows:
        start, end = cz_rows[0].start(), cz_rows[-1].end()
        cz_html = cz_html[:start] + ''.join(en_rows) + cz_html[end:]
    return cz_html

def generate_cz_work_html(pairs: List[Dict], translations: Dict) -> bool:
    """cz/work.html = en/work.html with Czech labels, Czech names and links to CZ pages."""
    en_file, cz_file = EN_DIR / 'work.html', CZ_DIR / 'work.html'
    if not en_file.exists():
        print("❌ ERROR: en/work.html not found")
        return False
    html = _strip_i18n_blocks(en_file.read_text(encoding='utf-8'))
    en_site = translations['en']['site']
    cz_site = translations['cz']['site']
    by_en = {p['en_slug']: p for p in pairs}

    html = html.replace('<html lang="en">', '<html lang="cs">', 1)
    for key in ('work_title', 'work_description', 'work_short_description', 'work_ld_description'):
        html = html.replace(f'"{en_site[key]}"', f'"{cz_site[key]}"')
    html = html.replace(f'<title>{en_site["work_title"]}</title>', f'<title>{cz_site["work_title"]}</title>')
    html = html.replace(f'{SITE_URL}/en/work.html', f'{SITE_URL}/cz/work.html')
    for key in ('nav_work', 'nav_progress', 'nav_about'):
        html = html.replace(f'alt="{en_site[key]}" class="nav-gif"', f'alt="{cz_site[key]}" class="nav-gif"')
    for key in [k for k in en_site if k.startswith('filter_')]:
        name = key[len('filter_'):]
        html = re.sub(rf'(data-filter="{name}">)[^<]*(</td>)',
                      lambda m: m.group(1) + cz_site[key] + m.group(2), html)

    def project_row(m):
        row = m.group(0)
        slug = re.search(r'href="projects/([^"]+)\.html"', row).group(1)
        meta = re.search(r'<div class="project-meta">([^<]*)</div>', row)
        if meta:
            row = row.replace(meta.group(0), f'<div class="project-meta">{translate_type_display(meta.group(1), translations)}</div>', 1)
        if slug in by_en:
            pair = by_en[slug]
            row = row.replace(f'href="projects/{slug}.html"', f'href="projects/{pair["cz_slug"]}.html"', 1)
            row = row.replace(f'<span class="project-title-text">{pair["en_name"]}</span>',
                              f'<span class="project-title-text">{pair["cz_name"]}</span>', 1)
            row = row.replace(f'alt="{pair["en_name"]} preview"', f'alt="{pair["cz_name"]}"', 1)
        else:
            row = row.replace(f'href="projects/{slug}.html"', f'href="../en/projects/{slug}.html" hreflang="en"', 1)
        return row

    html = re.sub(r'<tr class="project-cell[^"]*".*?</tr>', project_row, html, flags=re.DOTALL)
    cz_file.write_text(html, encoding='utf-8')
    print(f"  ✓ Generated: {cz_file}")
    return True

def build_i18n() -> bool:
    """Link the CZ and EN versions of the site (see section comment above)."""
    print("=" * 60)
    print("Linking CZ / EN language versions")
    print("=" * 60)
    translations = load_translations()
    pairs = get_language_pairs()
    by_en = {p['en_slug']: p for p in pairs}
    print(f"  ✓ {len(pairs)} project pages exist in both languages")

    if not generate_cz_work_html(pairs, translations):
        return False

    page_pairs = list(I18N_STATIC_PAIRS)
    page_pairs += [(f"en/projects/{p['en_slug']}.html", f"cz/projects/{p['cz_slug']}.html") for p in pairs]
    paired_en = {en for en, _ in page_pairs}
    paired_cz = {cz for _, cz in page_pairs}

    # Pages without a counterpart: switch to the other language's work page, no hreflang
    for f in sorted(PROJECTS_DIR.glob('*.html')):
        if str(f) not in paired_en:
            page_pairs.append((str(f), None))
    for f in sorted((CZ_DIR / 'projects').glob('*.html')):
        if str(f) not in paired_cz:
            page_pairs.append((None, str(f)))

    updated = 0
    for en_page, cz_page in page_pairs:
        for page, other, lang in ((en_page, cz_page, 'en'), (cz_page, en_page, 'cz')):
            if not page or not Path(page).exists():
                continue
            target_lang = 'cz' if lang == 'en' else 'en'
            html = original = Path(page).read_text(encoding='utf-8')
            html = _strip_i18n_blocks(html)
            if lang == 'cz' and other and '/projects/' in page and Path(other).exists():
                html = _sync_cz_project(html, Path(other).read_text(encoding='utf-8'), by_en, translations)
            html = _drop_dead_related(html, page)
            if other and Path(other).exists():
                en_path, cz_path = (page, other) if lang == 'en' else (other, page)
                html = _set_alternates(html, en_path, cz_path)
                switch_target = other
            else:
                switch_target = f"{'cz' if target_lang == 'cz' else 'en'}/work.html"
            html = _set_switch(html, _rel(switch_target, page), target_lang, translations)
            if html != original:
                Path(page).write_text(html, encoding='utf-8')
                updated += 1
    print(f"  ✓ Updated {updated} pages")
    return True

# ============================================================================
# SEO POST-PASS
# ============================================================================
# Runs over every public HTML page after the pages are built and linked
# (`python build_smart.py --seo`; --build-work, --i18n and single-project
# builds run it automatically). Like the i18n pass it works on the finished
# HTML, so it also covers the hand-maintained pages (index, about, progress)
# and project pages that were edited after they were generated.
# It is idempotent: additions are wrapped in <!-- seo:... --> markers and
# everything else is a deterministic in-place rewrite.
#
# What it does:
#   - meta description / og:description / twitter:description of project pages
#   - JSON-LD: Person + WebSite (home), ProfilePage (about), CollectionPage (work),
#     VisualArtwork + ExhibitionEvent + BreadcrumbList (projects)
#   - favicon links, og:site_name, og:locale, og:image size, 1200x630 preview images
#   - robots noindex for SEO_NOINDEX_PAGES (also left out of sitemap.xml)
#   - images: alt from the caption, width/height, lazy loading, srcset (medium + full)

PERSON_ID = f"{SITE_URL}/#person"
WEBSITE_ID = f"{SITE_URL}/#website"
PERSON_NAME = "Viktor Dedek"
# Spellings people search for; never shown on the pages.
PERSON_ALTERNATE_NAMES = ["Viktor Dědek"]
# Pages about the same person elsewhere (profiles only, not single events).
PERSON_SAME_AS = [
    "https://www.instagram.com/brother_of_dedek/",
    "https://www.linkedin.com/in/viktor-dedek-5208a417b/",
    "https://x.com/viktor_dedek",
    "https://soundcloud.com/viktor-dedek-106155248",
    "https://www.zhdk.ch/en/doctoralstudies/pre-doc-programme-transforming-environments-10710/participants-10717/viktor-dedek-19200",
]
PERSON_ALUMNI = [
    {"@type": "CollegeOrUniversity", "name": "UMPRUM – Academy of Arts, Architecture and Design in Prague", "url": "https://www.umprum.cz/"},
    {"@type": "CollegeOrUniversity", "name": "Zurich University of the Arts (ZHdK)", "url": "https://www.zhdk.ch/"},
]
PERSON_TEXT = {
    'en': {'job': "Contemporary artist",
           'description': "Contemporary artist interested in what games and virtual worlds do to us."},
    'cz': {'job': "Současný umělec",
           'description': "Současný umělec, kterého zajímá, co s námi dělají hry a virtuální světy."},
}
# Pages kept out of search results and out of sitemap.xml.
# progress.html only says "Under Construction"; take it off this list once it has content.
SEO_NOINDEX_PAGES = {'en/progress.html', 'cz/progress.html'}
SEO_DESCRIPTION_MAX = 160
OG_IMAGE_SIZE = (1200, 630)
# Project pages are at most 800 px wide (see .projects-table in style.css).
IMG_SIZES = "(max-width: 800px) 100vw, 800px"
COUNTRY_CODES = {
    'czech republic': 'CZ', 'česká republika': 'CZ', 'česko': 'CZ', 'czechia': 'CZ',
    'switzerland': 'CH', 'švýcarsko': 'CH', 'germany': 'DE', 'německo': 'DE',
    'austria': 'AT', 'rakousko': 'AT', 'slovakia': 'SK', 'slovensko': 'SK',
    'poland': 'PL', 'polsko': 'PL', 'france': 'FR', 'francie': 'FR',
    'hungary': 'HU', 'maďarsko': 'HU', 'netherlands': 'NL', 'nizozemsko': 'NL',
    'united kingdom': 'GB', 'uk': 'GB', 'velká británie': 'GB', 'usa': 'US', 'united states': 'US',
}
_MONTHS = {m: i + 1 for i, m in enumerate(
    ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'])}
_IMG_SIZE_CACHE: Dict[str, Optional[Tuple[int, int]]] = {}


def _attr(text: str) -> str:
    """Escape text for use inside a double-quoted HTML attribute."""
    import html as _html
    return _html.escape(_html.unescape(text), quote=True)


def _plain(text: str) -> str:
    """Strip HTML tags, markdown links/emphasis and wiki links from a piece of source text."""
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'\[\[([^\]]+)\]\]', r'\1', text)
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    text = re.sub(r'(\*\*|__|\*|`)', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def _truncate(text: str, limit: int) -> str:
    """Cut at a word boundary and end with an ellipsis; never cuts a word in half."""
    if len(text) <= limit:
        return text
    cut = text[:limit - 1]
    if ' ' in cut:
        cut = cut[:cut.rfind(' ')]
    return cut.rstrip(' ,;:–-(') + '…'


def _iso_date(value: str) -> Optional[str]:
    """'Nov 11th, 2026' (Logseq journal format) -> '2026-11-11'."""
    m = re.search(r'([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})', value or '')
    if m and m.group(1).lower() in _MONTHS:
        return f"{int(m.group(3)):04d}-{_MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', value or '')
    return m.group(0) if m else None


def _project_authors(metadata: Dict) -> List[str]:
    authors = [a.strip() for a in re.sub(r'[\[\]]', '', metadata.get('author', '')).split(',') if a.strip()]
    return authors or [PERSON_NAME]


def _project_type_tokens(metadata: Dict) -> List[str]:
    """Medium/art form words from type:: ('exhibition, solo,' -> ['exhibition'])."""
    tokens = [t.strip().lower() for t in metadata.get('type', '').split(',') if t.strip()]
    return [t for t in tokens if t not in ('solo', 'group')]


def _project_artform(metadata: Dict, language: str, translations: Dict) -> str:
    tokens = _project_type_tokens(metadata)
    if not tokens:
        return ''
    if language == 'cz':
        return translate_project_type(', '.join(tokens), 'cz', translations)
    text = ', '.join(tokens)
    return text[:1].upper() + text[1:]


def _first_text(sections: Dict) -> str:
    """First paragraph of the 'about' section, else the first paragraph on the page."""
    for section in sections.get('content', []):
        if section['type'] == 'header' and section.get('content'):
            title = section.get('title', '').lower()
            if 'about' in title or title.startswith('o '):
                return _plain(section['content'][0].get('text', ''))
    for section in sections.get('content', []):
        if section['type'] == 'paragraph' and section.get('text'):
            return _plain(section['text'])
        if section['type'] == 'header' and section.get('content'):
            return _plain(section['content'][0].get('text', ''))
    return ''


def seo_project_description(metadata: Dict, sections: Dict, language: str, translations: Dict) -> str:
    """
    Search-result snippet for a project page, at most SEO_DESCRIPTION_MAX characters:
      EN: 'Changeling, 2024. Installation, audio by Viktor Dedek. <summary>'
      CZ: 'Měňavec, 2024. Instalace, audio – Viktor Dedek. <shrnutí>'
    The summary is description:: from the page, else the first paragraph of its text.
    """
    name = metadata.get('name-cz') if language == 'cz' and metadata.get('name-cz') else metadata.get('name-en', '')
    name = urllib.parse.unquote(name)
    year = re.sub(r'\s*-\s*', '–', str(metadata.get('year', '')).strip().rstrip(','))
    authors = _project_authors(metadata)
    if len(authors) > 3:
        others = 'a další' if language == 'cz' else 'and others'
        authors_text = f"{PERSON_NAME} {others}"
    elif len(authors) > 1:
        joiner = ' a ' if language == 'cz' else ' and '
        authors_text = ', '.join(authors[:-1]) + joiner + authors[-1]
    else:
        authors_text = authors[0]
    artform = _project_artform(metadata, language, translations)
    if language == 'cz':
        credit = f"{artform} – {authors_text}." if artform else f"{authors_text}."
    else:
        credit = f"{artform} by {authors_text}." if artform else f"By {authors_text}."
    lead = f"{name}, {year}. {credit}" if year else f"{name}. {credit}"

    summary = _plain(metadata.get('description', ''))
    if not summary or summary.lower() == 'short description':
        summary = _first_text(sections)
    if not summary:
        return _truncate(lead, SEO_DESCRIPTION_MAX)
    summary = summary[:1].upper() + summary[1:]
    room = SEO_DESCRIPTION_MAX - len(lead) - 1
    if room < 40:
        return _truncate(lead, SEO_DESCRIPTION_MAX)
    if len(summary) <= room:
        if summary[-1] not in '.!?…':
            summary = summary + '.' if len(summary) < room else summary
        return f"{lead} {summary}"
    return f"{lead} {_truncate(summary, room)}"


def _person_node(language: str, full: bool = False) -> Dict:
    """Person for JSON-LD. Short reference by default, the full record on home and about."""
    node = {"@type": "Person", "@id": PERSON_ID, "name": PERSON_NAME, "url": f"{SITE_URL}/"}
    if full:
        text = PERSON_TEXT[language]
        node.update({
            "alternateName": PERSON_ALTERNATE_NAMES,
            "jobTitle": text['job'],
            "description": text['description'],
            "email": "viktor@viktordedek.com",
            "homeLocation": {"@type": "Place", "address": {
                "@type": "PostalAddress", "addressLocality": "Praha" if language == 'cz' else "Prague", "addressCountry": "CZ"}},
            "alumniOf": PERSON_ALUMNI,
            "sameAs": PERSON_SAME_AS,
        })
    return node


def _seo_project_index() -> Dict[str, Dict]:
    """Map 'en/projects/slug.html' / 'cz/projects/slug.html' -> source data of that page."""
    index = {}
    for md_file in sorted(LOGSEQ_DIR.glob('*.md')):
        content = md_file.read_text(encoding='utf-8')
        metadata = parse_metadata(content)
        if 'year' not in metadata:
            continue
        language = detect_language(md_file)
        name_en = urllib.parse.unquote(metadata.get('name-en', md_file.stem.replace('___CZ', '')))
        name = metadata.get('name-cz') if language == 'cz' and metadata.get('name-cz') else name_en
        metadata['name-en'] = name_en
        page = f"{language}/projects/{slugify(name)}.html"
        if Path(page).exists():
            index[page] = {'metadata': metadata, 'content': content, 'language': language,
                           'name': name, 'name_en': name_en}
    # Name of the same project in the other language (for alternateName)
    for pair in get_language_pairs():
        en_page, cz_page = f"en/projects/{pair['en_slug']}.html", f"cz/projects/{pair['cz_slug']}.html"
        if en_page in index and cz_page in index:
            index[en_page]['other_name'] = index[cz_page]['name']
            index[cz_page]['other_name'] = index[en_page]['name']
    return index


def _page_images(html: str, page: str) -> List[str]:
    """Absolute URLs of the documentation photos on a project page, in page order."""
    urls = []
    for src in re.findall(r'<img[^>]+src="([^"]*assets/images/[^"]+)"', html):
        path = os.path.normpath(Path(page).parent / src).replace(os.sep, '/')
        url = f"{SITE_URL}/{path}"
        if url not in urls:
            urls.append(url)
    return urls


def _project_ld(page: str, info: Dict, html: str, description: str, translations: Dict) -> List[Dict]:
    metadata, language = info['metadata'], info['language']
    lang_code = 'cs' if language == 'cz' else 'en'
    url = f"{SITE_URL}/{page}"
    work_id = f"{url}#work"
    tokens = _project_type_tokens(metadata)
    is_text = bool(tokens) and all(t in ('text', 'research', 'publication', 'essay') for t in tokens)

    creators = []
    for author in _project_authors(metadata):
        creators.append(_person_node(language) if author == PERSON_NAME else {"@type": "Person", "name": author})
    work = {
        "@type": "CreativeWork" if is_text else "VisualArtwork",
        "@id": work_id,
        "name": info['name'],
        "url": url,
        "mainEntityOfPage": url,
        "inLanguage": lang_code,
        "creator": creators if len(creators) > 1 else creators[0],
    }
    if info.get('other_name') and info['other_name'] != info['name']:
        work["alternateName"] = info['other_name']
    year = re.search(r'(19|20)\d{2}', str(metadata.get('year', '')))
    if year:
        work["dateCreated"] = year.group(0)
    artform = _project_artform(metadata, language, translations)
    if artform:
        work["genre" if is_text else "artform"] = artform
    if metadata.get('materials') and not is_text:
        work["artMedium"] = _plain(metadata['materials'])
    work["description"] = description
    images = _page_images(html, page)
    if images:
        work["image"] = images if len(images) > 1 else images[0]
    graph = [work]

    for i, exhibition in enumerate(metadata.get('exhibitions_list', []), 1):
        props = exhibition.get('properties', {})
        # 'Nov-Dec 2026: Two-person exhibition "Měňavec", GAFU, Ostrava' -> drop the date prefix
        name = re.sub(r'^[^:]{0,40}\b(?:19|20)\d{2}[^:]{0,12}:\s*', '', _plain(exhibition['title'])) or _plain(exhibition['title'])
        event = {"@type": "ExhibitionEvent", "@id": f"{url}#exhibition-{i}", "name": name}
        start, end = _iso_date(props.get('start', '')), _iso_date(props.get('end', ''))
        if start:
            event["startDate"] = start
        if end:
            event["endDate"] = end
        if props.get('place') or props.get('town'):
            place = {"@type": "Place", "name": _plain(props.get('place') or props.get('town'))}
            address = {"@type": "PostalAddress"}
            if props.get('town'):
                address["addressLocality"] = _plain(props['town'])
            if props.get('country'):
                country = _plain(props['country'])
                address["addressCountry"] = COUNTRY_CODES.get(country.lower(), country)
            if len(address) > 1:
                place["address"] = address
            event["location"] = place
        link = re.search(r'\((https?://[^)\s]+)\)', props.get('link', '')) or re.search(r'(https?://\S+)', props.get('link', ''))
        if link:
            event["sameAs"] = link.group(1)
        event["workFeatured"] = {"@id": work_id}
        graph.append(event)

    site = translations.get(language, {}).get('site', {})
    graph.append({
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": PERSON_NAME, "item": f"{SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": site.get('nav_work', 'Work'), "item": f"{SITE_URL}/{language}/work.html"},
            {"@type": "ListItem", "position": 3, "name": info['name'], "item": url},
        ],
    })
    return graph


def _static_ld(page: str, html: str, language: str, index: Dict) -> Optional[List[Dict]]:
    lang_code = 'cs' if language == 'cz' else 'en'
    url = f"{SITE_URL}/" if page == 'index.html' else f"{SITE_URL}/{page}"
    title = re.search(r'<title>([^<]*)</title>', html)
    desc = re.search(r'<meta name="description" content="([^"]*)"', html)
    import html as _html
    name = _html.unescape(title.group(1)) if title else PERSON_NAME
    description = _html.unescape(desc.group(1)) if desc else ''
    if page == 'index.html':
        return [
            {"@type": "WebSite", "@id": WEBSITE_ID, "url": f"{SITE_URL}/", "name": PERSON_NAME,
             "alternateName": PERSON_ALTERNATE_NAMES, "inLanguage": ["en", "cs"],
             "publisher": {"@id": PERSON_ID}},
            _person_node('en', full=True),
        ]
    base = {"@id": url, "url": url, "name": name, "inLanguage": lang_code,
            "isPartOf": {"@type": "WebSite", "@id": WEBSITE_ID, "url": f"{SITE_URL}/", "name": PERSON_NAME}}
    if description:
        base["description"] = description
    if page.endswith('/about.html'):
        return [{"@type": "ProfilePage", **base, "mainEntity": _person_node(language, full=True)}]
    if page.endswith('/work.html'):
        items = []
        for slug in re.findall(r'href="projects/([^"]+\.html)"', html):
            project = index.get(f"{language}/projects/{slug}")
            item_url = f"{SITE_URL}/{language}/projects/{slug}"
            if project and item_url not in [i['url'] for i in items]:
                items.append({"@type": "ListItem", "position": len(items) + 1, "url": item_url, "name": project['name']})
        node = {"@type": "CollectionPage", **base, "about": _person_node(language)}
        if items:
            node["mainEntity"] = {"@type": "ItemList", "itemListElement": items}
        return [node]
    if page.endswith('/progress.html'):
        return [{"@type": "WebPage", **base, "author": _person_node(language)}]
    return None


def _set_ld(html: str, graph: Optional[List[Dict]]) -> str:
    """Replace every JSON-LD block of the page with one @graph block."""
    html = re.sub(r'\n?[ \t]*(?:<!-- Structured Data \(JSON-LD\) -->\s*)?<script type="application/ld\+json">.*?</script>',
                  '', html, flags=re.DOTALL)
    if not graph:
        return html
    data = json.dumps({"@context": "https://schema.org", "@graph": graph}, indent=2, ensure_ascii=False)
    data = data.replace('</', '<\\/')
    block = ('  <!-- seo:ld -->\n  <script type="application/ld+json">\n'
             + '\n'.join('  ' + line for line in data.split('\n'))
             + '\n  </script>\n  <!-- /seo:ld -->\n')
    return html.replace('</head>', block + '</head>', 1)


def _set_meta(html: str, attr: str, key: str, value: str) -> str:
    """Set the content of an existing <meta name=...> / <meta property=...> tag."""
    return re.sub(rf'(<meta {attr}="{re.escape(key)}" content=")[^"]*(")',
                  lambda m: m.group(1) + _attr(value) + m.group(2), html)


def _image_size(path: str) -> Optional[Tuple[int, int]]:
    if path not in _IMG_SIZE_CACHE:
        try:
            from PIL import Image
            with Image.open(path) as im:
                _IMG_SIZE_CACHE[path] = im.size
        except Exception:
            _IMG_SIZE_CACHE[path] = None
    return _IMG_SIZE_CACHE[path]


def _og_preview(image_url: str) -> Optional[str]:
    """
    Make (or reuse) a 1200x630 JPEG crop of a project photo for link previews.
    Returns its absolute URL, or None when the source is missing or Pillow is not installed.
    """
    rel = image_url[len(SITE_URL) + 1:]
    source = Path(rel)
    m = re.match(r'(assets/images/[^/]+)/(?:full|medium)/(.+?)-(?:full|medium)\.\w+$', rel)
    if not m or not source.exists():
        return None
    target = Path(m.group(1)) / 'og' / f"{m.group(2)}-og.jpg"
    if not target.exists() or target.stat().st_mtime < source.stat().st_mtime:
        try:
            from PIL import Image, ImageOps
            with Image.open(source) as im:
                im = ImageOps.exif_transpose(im).convert('RGB')
                target.parent.mkdir(parents=True, exist_ok=True)
                ImageOps.fit(im, OG_IMAGE_SIZE, Image.LANCZOS, centering=(0.5, 0.5)).save(
                    target, 'JPEG', quality=84, optimize=True, progressive=True)
        except Exception as e:
            print(f"  ⚠️  No preview image for {rel}: {e}")
            return None
    return f"{SITE_URL}/{target.as_posix()}"


def _seo_head(html: str, page: str, language: str, is_project: bool, alt_text: str) -> str:
    lines = [
        '<link rel="icon" href="/favicon.ico" sizes="48x48">',
        '<link rel="icon" type="image/png" sizes="96x96" href="/favicon-96.png">',
        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">',
    ]
    if page in SEO_NOINDEX_PAGES:
        lines.append('<meta name="robots" content="noindex, follow">')
    og_image = re.search(r'<meta property="og:image" content="([^"]+)"', html)
    if og_image:
        image_url = og_image.group(1)
        if is_project:
            # A photo from the page, never an animated GIF; cropped to the size link previews expect
            photos = [u for u in _page_images(html, page) if not u.lower().endswith('.gif')]
            preview = _og_preview(photos[0]) if photos else None
            if preview:
                image_url = preview
                html = _set_meta(html, 'property', 'og:image', image_url)
                html = _set_meta(html, 'name', 'twitter:image', image_url)
            html = _set_meta(html, 'property', 'og:type', 'article')
        locale, other = ('cs_CZ', 'en_US') if language == 'cz' else ('en_US', 'cs_CZ')
        lines.append(f'<meta property="og:site_name" content="{PERSON_NAME}">')
        lines.append(f'<meta property="og:locale" content="{locale}">')
        if 'hreflang="x-default"' in html or page == 'index.html':
            lines.append(f'<meta property="og:locale:alternate" content="{other}">')
        size = _image_size(image_url[len(SITE_URL) + 1:]) if image_url.startswith(SITE_URL + '/') else None
        if size:
            lines.append(f'<meta property="og:image:width" content="{size[0]}">')
            lines.append(f'<meta property="og:image:height" content="{size[1]}">')
        if alt_text:
            lines.append(f'<meta property="og:image:alt" content="{_attr(alt_text)}">')
    block = '  <!-- seo:head -->\n' + ''.join(f'  {line}\n' for line in lines) + '  <!-- /seo:head -->\n'
    return html.replace('</head>', block + '</head>', 1)


def _seo_images(html: str, page: str, language: str, translations: Dict, is_project: bool) -> str:
    """alt from the caption, intrinsic size, lazy loading and srcset for photos; Czech alt for nav icons."""
    if language == 'cz':
        en_site, cz_site = translations['en']['site'], translations['cz']['site']
        for key in ('nav_work', 'nav_progress', 'nav_about'):
            html = html.replace(f'alt="{en_site[key]}" class="nav-gif"', f'alt="{cz_site[key]}" class="nav-gif"')

    seen_alts: Dict[str, int] = {}
    state = {'photos': 0}

    def rewrite(match):
        tag = match.group(0)
        attrs = dict(re.findall(r'([\w:-]+)="([^"]*)"', tag))
        src = attrs.get('src', '')
        if 'assets/images/' not in src:
            return tag
        order = [k for k, _ in re.findall(r'([\w:-]+)="([^"]*)"', tag)]
        state['photos'] += 1

        if is_project and attrs.get('title', '').strip():
            alt = attrs['title'].strip()
            seen_alts[alt] = seen_alts.get(alt, 0) + 1
            if seen_alts[alt] > 1:
                alt = f"{alt} ({seen_alts[alt]})"
            attrs['alt'] = alt

        path = os.path.normpath(Path(page).parent / src)
        size = _image_size(path)
        if size:
            attrs['width'], attrs['height'] = str(size[0]), str(size[1])
        medium_src = re.sub(r'/full/(.+)-full(\.\w+)$', r'/medium/\1-medium\2', src)
        if medium_src != src and size:
            medium_size = _image_size(os.path.normpath(Path(page).parent / medium_src))
            if medium_size and medium_size[0] < size[0]:
                attrs['srcset'] = f"{medium_src} {medium_size[0]}w, {src} {size[0]}w"
                attrs['sizes'] = IMG_SIZES
        if is_project and state['photos'] == 1:
            attrs.pop('loading', None)
            attrs['fetchpriority'] = 'high'
        else:
            attrs['loading'] = 'lazy'
        attrs['decoding'] = 'async'

        wanted = ['src', 'srcset', 'sizes', 'alt', 'title', 'width', 'height', 'loading', 'fetchpriority', 'decoding']
        keys = [k for k in wanted if k in attrs] + [k for k in order if k not in wanted]
        return '<img ' + ' '.join(f'{k}="{attrs[k]}"' for k in keys) + '>'

    return re.sub(r'<img\b[^>]*>', rewrite, html)


def seo_public_pages() -> List[str]:
    pages = ['index.html', '404.html']
    for folder in (EN_DIR, CZ_DIR):
        pages += sorted(str(f).replace(os.sep, '/') for f in folder.glob('*.html'))
        pages += sorted(str(f).replace(os.sep, '/') for f in (folder / 'projects').glob('*.html'))
    return [p for p in pages if Path(p).exists()]


def build_seo() -> bool:
    """Apply the SEO post-pass to every public page (see section comment above)."""
    print("=" * 60)
    print("SEO pass: descriptions, structured data, previews, images")
    print("=" * 60)
    translations = load_translations()
    index = _seo_project_index()
    updated = 0
    for page in seo_public_pages():
        html = original = Path(page).read_text(encoding='utf-8')
        language = 'cz' if page.startswith('cz/') else 'en'
        info = index.get(page)
        html = re.sub(r'[ \t]*<!-- seo:(\w+) -->.*?<!-- /seo:\1 -->\n?', '', html, flags=re.DOTALL)

        alt_text = ''
        if info:
            description = seo_project_description(info['metadata'], extract_content_sections(info['content']), language, translations)
            html = _set_meta(html, 'name', 'description', description)
            html = _set_meta(html, 'property', 'og:description', description)
            html = _set_meta(html, 'name', 'twitter:description', description)
        html = _seo_images(html, page, language, translations, is_project=bool(info))
        if info:
            first_alt = re.search(r'<img src="[^"]*assets/images/[^"]*"[^>]*? alt="([^"]*)"', html)
            alt_text = first_alt.group(1) if first_alt else info['name']
            html = _set_ld(html, _project_ld(page, info, html, description, translations))
        elif page != '404.html':
            graph = _static_ld(page, html, language, index)
            if graph is not None:
                html = _set_ld(html, graph)
        html = _seo_head(html, page, language, is_project=bool(info), alt_text=alt_text)
        if html != original:
            Path(page).write_text(html, encoding='utf-8')
            updated += 1
    print(f"  ✓ Updated {updated} pages")
    return True

def find_markdown_file(project_name):
    """Find markdown file by project name or slug"""
    # Try direct match first
    md_file = LOGSEQ_DIR / f"{project_name}.md"
    if md_file.exists():
        return md_file
    
    # Try case-insensitive search
    for f in LOGSEQ_DIR.glob('*.md'):
        if f.stem.lower() == project_name.lower():
            return f
    
    # Try searching by slug match
    search_slug = slugify(project_name)
    for f in LOGSEQ_DIR.glob('*.md'):
        file_slug = slugify(f.stem)
        if file_slug == search_slug:
            return f
    
    return None

def build_single_project(project_name):
    """Build a single project page from markdown"""
    
    print("=" * 60)
    print(f"Building project: {project_name}")
    print("=" * 60)
    print()
    
    # Find markdown file
    md_file = find_markdown_file(project_name)
    if not md_file:
        print(f"❌ ERROR: Markdown file not found for: {project_name}")
        print(f"   Searched in: {LOGSEQ_DIR}")
        return False
    
    print(f"✓ Found markdown: {md_file.name}")
    
    # Detect language from filename
    language = detect_language(md_file)
    print(f"✓ Detected language: {language.upper()}")
    
    # Load translations
    translations = load_translations()
    
    # Get output directories for this language
    lang_dir, projects_dir = get_output_dirs(language)
    
    # Load template
    if not TEMPLATE_FILE.exists():
        print(f"❌ ERROR: Template file not found: {TEMPLATE_FILE}")
        return False
    
    with open(TEMPLATE_FILE, 'r', encoding='utf-8') as f:
        template = f.read()
    
    print(f"✓ Template loaded: {TEMPLATE_FILE}")
    print()
    
    # Create directories
    projects_dir.mkdir(parents=True, exist_ok=True)
    IMAGES_DIR.mkdir(exist_ok=True)
    
    try:
        # Read metadata first to get project slug
        with open(md_file, 'r', encoding='utf-8') as f:
            content = f.read()
        metadata = parse_metadata(content)
        
        if 'year' not in metadata:
            print(f"❌ ERROR: Project has no 'year' metadata")
            return False
        
        # Use name-cz for Czech projects, name-en for English
        name_key = 'name-cz' if language == 'cz' else 'name-en'
        project_slug = slugify(metadata.get(name_key, metadata.get('name-en', md_file.stem)))
        output_file = projects_dir / f"{project_slug}.html"
        
        print(f"Generating HTML...")
        print(f"  Language: {language.upper()}")
        print(f"  Project slug: {project_slug}")
        print(f"  Output file: {output_file}")
        print()
        
        # Generate HTML with language support
        result = generate_project_from_template(md_file, template, project_slug, language=language, translations=translations)
        
        if result[0] is None:
            print(f"❌ ERROR: Failed to generate HTML")
            return False
        
        html_content, metadata = result
        
        # Write HTML file (overwrite if exists)
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        print()
        print("=" * 60)
        print(f"✅ SUCCESS! Generated: {output_file}")
        print("=" * 60)
        print()
        print(f"  Project: {metadata.get('name-en', 'Unknown')}")
        print(f"  Year: {metadata.get('year', 'Unknown')}")
        print(f"  Type: {metadata.get('type', 'Unknown')}")
        print()
        
        # Keep the language switcher, hreflang and cz/work.html in sync
        build_i18n()
        build_seo()
        generate_sitemap()
        
        return True
    
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Build portfolio project pages from Logseq markdown + Taxonomy tools',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  # Build single project
  python build_smart.py Ludomancer
  python build_smart.py "Place of Family"
  
  # Generate work.html from all projects (also updates sitemap)
  python build_smart.py --build-work
  
  # Generate sitemap.xml only
  python build_smart.py --build-sitemap
  
  # Taxonomy tools
  python build_smart.py --show-related "Place of Family"
  python build_smart.py --list-tags
  python build_smart.py --audit-tags

The script will:
  1. Find the markdown file in logseq-data/pages/
  2. Copy images to assets/images/ProjectName/
  3. Generate HTML with auto-generated Related Projects
  4. (--build-work) Generate work.html with all projects + cz/work.html + sitemap.xml
  5. (--build-sitemap) Generate sitemap.xml with all pages
  6. (--i18n) Link CZ/EN versions (switcher, hreflang, cz/work.html) + sitemap.xml
  7. (--seo) SEO pass over all pages (runs automatically after 1, 4 and 6) + sitemap.xml
        '''
    )
    
    parser.add_argument(
        'project',
        type=str,
        nargs='?',
        help='Project name (as it appears in markdown filename)'
    )
    
    parser.add_argument(
        '--show-related',
        metavar='PROJECT',
        help='Show related projects for given project name'
    )
    
    parser.add_argument(
        '--list-tags',
        action='store_true',
        help='List all unique tags used across projects'
    )
    
    parser.add_argument(
        '--audit-tags',
        action='store_true',
        help='Audit taxonomy - show stats and potential issues'
    )
    
    parser.add_argument(
        '--build-work',
        action='store_true',
        help='Generate work.html from all projects (also updates sitemap)'
    )
    
    parser.add_argument(
        '--i18n',
        action='store_true',
        help='Link CZ/EN versions: cz/work.html, language switcher, hreflang, CZ related projects'
    )
    
    parser.add_argument(
        '--seo',
        action='store_true',
        help='SEO pass over all pages: descriptions, structured data, previews, image attributes + sitemap.xml'
    )
    
    parser.add_argument(
        '--build-sitemap',
        action='store_true',
        help='Generate sitemap.xml with all pages'
    )
    
    args = parser.parse_args()
    
    # Taxonomy commands
    if args.show_related:
        # Show related projects for a given project
        print("=" * 60)
        print(f"Finding related projects for: {args.show_related}")
        print("=" * 60)
        print()
        
        md_file = find_markdown_file(args.show_related)
        if not md_file:
            print(f"❌ ERROR: Project not found: {args.show_related}")
            sys.exit(1)
        
        with open(md_file, 'r', encoding='utf-8') as f:
            content = f.read()
        metadata = parse_metadata(content)
        
        master_tags = load_json(MASTER_TAGS_FILE)
        all_projects = get_all_project_metadata()
        
        if not master_tags:
            print("❌ ERROR: Master tags not found. Run from project root.")
            sys.exit(1)
        
        # Show IDF weights for this project's tags
        project_tags = extract_tags_from_metadata(metadata)
        idf_weights = calculate_tag_idf_weights(all_projects)
        
        print(f"Project tags with IDF weights (rare tags = higher weight):\n")
        for tag in project_tags:
            tag_clean = tag.lstrip('#')
            weight = idf_weights.get(tag_clean, 1.0)
            # Count how many projects have this tag
            count = sum(1 for _, m in all_projects if tag in extract_tags_from_metadata(m))
            print(f"  {tag:25s} → weight: {weight:4.2f}  (used in {count}/{len(all_projects)} projects)")
        print()
        print("-" * 60)
        print()
        
        related = find_related_projects(metadata, all_projects, master_tags, max_results=5)
        
        if not related:
            print("ℹ️  No related projects found (project may have no tags)")
            sys.exit(0)
        
        print(f"Found {len(related)} related projects:\n")
        for i, proj in enumerate(related, 1):
            print(f"{i}. {proj['name']} ({proj['year']})")
            print(f"   Similarity: {proj['similarity']:.0%}")
            print(f"   Matching tags: {', '.join(proj['matching_tags'])}")
            print()
        
        sys.exit(0)
    
    elif args.list_tags:
        # List all unique tags
        print("=" * 60)
        print("All unique tags across projects")
        print("=" * 60)
        print()
        
        all_projects = get_all_project_metadata()
        all_tags = set()
        tag_counts = {}
        
        for md_file, metadata in all_projects:
            tags = extract_tags_from_metadata(metadata)
            for tag in tags:
                all_tags.add(tag)
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
        
        if not all_tags:
            print("ℹ️  No tags found in projects")
            sys.exit(0)
        
        # Sort by frequency
        sorted_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)
        
        print(f"Total unique tags: {len(all_tags)}")
        print(f"Total projects: {len(all_projects)}\n")
        
        for tag, count in sorted_tags:
            print(f"{tag:30s} → {count:2d} project(s)")
        
        sys.exit(0)
    
    elif args.audit_tags:
        # Audit taxonomy
        print("=" * 60)
        print("Taxonomy Audit")
        print("=" * 60)
        print()
        
        master_tags = load_json(MASTER_TAGS_FILE)
        all_projects = get_all_project_metadata()
        
        if not master_tags:
            print("❌ ERROR: Master tags not found")
            sys.exit(1)
        
        # Collect all tags from projects
        project_tags = set()
        projects_without_tags = []
        projects_few_tags = []
        projects_many_tags = []
        
        for md_file, metadata in all_projects:
            tags = extract_tags_from_metadata(metadata)
            if not tags:
                projects_without_tags.append(metadata.get('name-en', md_file.stem))
            elif len(tags) < 3:
                projects_few_tags.append((metadata.get('name-en', md_file.stem), len(tags)))
            elif len(tags) > 7:
                projects_many_tags.append((metadata.get('name-en', md_file.stem), len(tags)))
            
            project_tags.update(tags)
        
        # Get master tags
        master_tag_list = set()
        for category in master_tags.get('categories', {}).values():
            if 'tags' in category:
                master_tag_list.update(f"#{tag}" for tag in category['tags'])
            if 'specific_games' in category:
                master_tag_list.update(f"#{tag}" for tag in category['specific_games'])
        
        # Find deprecated tags still in use
        deprecated = master_tags.get('deprecated_tags', {})
        deprecated_in_use = [tag for tag in project_tags if tag.lstrip('#') in deprecated]
        
        # Find tags not in master list
        unknown_tags = project_tags - master_tag_list
        
        # Find unused master tags
        unused_tags = master_tag_list - project_tags
        
        # Report
        print(f"📊 Statistics:")
        print(f"   Projects: {len(all_projects)}")
        print(f"   Unique tags in use: {len(project_tags)}")
        print(f"   Master taxonomy tags: {len(master_tag_list)}")
        print()
        
        if projects_without_tags:
            print(f"⚠️  Projects without tags ({len(projects_without_tags)}):")
            for proj in projects_without_tags:
                print(f"   - {proj}")
            print()
        
        if projects_few_tags:
            print(f"ℹ️  Projects with < 3 tags ({len(projects_few_tags)}):")
            for proj, count in projects_few_tags:
                print(f"   - {proj} ({count} tags)")
            print()
        
        if projects_many_tags:
            print(f"ℹ️  Projects with > 7 tags ({len(projects_many_tags)}):")
            for proj, count in projects_many_tags:
                print(f"   - {proj} ({count} tags)")
            print()
        
        if deprecated_in_use:
            print(f"❌ Deprecated tags still in use ({len(deprecated_in_use)}):")
            for tag in deprecated_in_use:
                replacement = deprecated.get(tag.lstrip('#'), 'N/A')
                print(f"   - {tag} → {replacement}")
            print()
        
        if unknown_tags:
            print(f"⚠️  Tags not in master taxonomy ({len(unknown_tags)}):")
            for tag in sorted(unknown_tags):
                print(f"   - {tag}")
            print()
        
        if unused_tags and len(unused_tags) < 15:
            print(f"ℹ️  Unused tags in master taxonomy ({len(unused_tags)}):")
            for tag in sorted(unused_tags):
                print(f"   - {tag}")
            print()
        
        print("✅ Audit complete")
        sys.exit(0)
    
    elif args.i18n:
        success = build_i18n() and build_seo() and generate_sitemap()
        sys.exit(0 if success else 1)
    
    elif args.seo:
        success = build_seo() and generate_sitemap()
        sys.exit(0 if success else 1)
    
    elif args.build_sitemap:
        # Generate sitemap only
        success = generate_sitemap()
        sys.exit(0 if success else 1)
    
    elif args.build_work:
        # Generate work.html (automatically generates sitemap too)
        success = generate_work_html()
        sys.exit(0 if success else 1)
    
    # Default: Build project
    if not args.project:
        parser.print_help()
        sys.exit(1)
    
    success = build_single_project(args.project)
    sys.exit(0 if success else 1)

