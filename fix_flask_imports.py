#!/usr/bin/env python3
"""
Script to remove Flask imports and replace current_app usage
"""
import os
import re

# Files to update
files_to_update = [
    'layers/permanent_memory_user_details.py',
    'layers/permanent_memory_geolocation.py',
    'layers/fbi_layer.py',
    'layers/word_cloud_email_verification.py',
    'layers/ipLayerController.py',
    'layers/word_cloud_name_verification.py',
    'layers/energico.py',
    'layers/word_cloud.py',
    'layers/intenso.py',
    'layers/geolocation_layer.py',
    'services/field_analyzer.py',
    'services/layerService.py',
    'services/contactData.py',
    'services/plans_service.py',
    'services/sentry_instrumentation.py',
    'services/faqs_service.py',
    'services/logService.py',
    'services/access_control.py',
    'services/pdf_service.py',
    'services/fbi_service.py',
    'services/flexible_build_service.py',
    'services/layer_executor.py',
    'services/user_service.py',
]

def fix_file(filepath):
    """Fix Flask imports in a single file"""
    if not os.path.exists(filepath):
        print(f"Skipping {filepath} - file not found")
        return
    
    with open(filepath, 'r') as f:
        content = f.read()
    
    original_content = content
    
    # Remove Flask imports
    content = re.sub(r'from flask import current_app\n', '', content)
    content = re.sub(r'from flask import jsonify\n', '', content)
    content = re.sub(r'from flask import current_app, request\n', '', content)
    content = re.sub(r'from flask import request\n', '', content)
    content = re.sub(r', current_app', '', content)
    
    # Replace current_app.config.get("SENTRY_ENABLED") with direct check
    content = re.sub(
        r'if current_app and current_app\.config\.get\("SENTRY_ENABLED"\):',
        'from env import SENTRY_DSN\n    if SENTRY_DSN:',
        content
    )
    content = re.sub(
        r'current_app\.config\.get\("SENTRY_ENABLED"\)',
        'bool(SENTRY_DSN)',
        content
    )
    
    # Replace jsonify usage
    content = re.sub(r'return jsonify\(', 'return ', content)
    
    if content != original_content:
        with open(filepath, 'w') as f:
            f.write(content)
        print(f"✓ Fixed {filepath}")
    else:
        print(f"- No changes needed for {filepath}")

if __name__ == '__main__':
    print("Fixing Flask imports...")
    for file in files_to_update:
        fix_file(file)
    print("\nDone!")
