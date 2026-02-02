#!/usr/bin/env python3

import argparse
import shutil
from pathlib import Path
from typing import Dict, List, Tuple

from app.core.config import get_settings

settings = get_settings()


def get_directory_size(path: Path) -> int:
    total = 0
    if path.exists():
        for item in path.rglob('*'):
            if item.is_file():
                total += item.stat().st_size
    return total


def format_size(size_bytes: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} TB"


def clear_directory(path: Path, name: str, pattern: str = '*') -> Tuple[bool, int, str]:
    if not path.exists():
        return True, 0, f"{name} directory does not exist"
    
    size_before = get_directory_size(path)
    items_removed = 0
    
    try:
        for item in path.glob(pattern):
            if item.is_file():
                item.unlink()
                items_removed += 1
            elif item.is_dir():
                shutil.rmtree(item)
                items_removed += 1
        
        size_after = get_directory_size(path)
        size_freed = size_before - size_after
        
        return True, items_removed, f"Cleared {items_removed} items, freed {format_size(size_freed)}"
    except Exception as e:
        return False, items_removed, f"Error: {str(e)}"


def clear_embedding_models() -> Tuple[bool, int, str]:
    model_dir = settings.MODEL_CACHE_DIR
    
    patterns_to_clear = [
        'sentence-transformers_*',
        'models--sentence-transformers--*',
        '*--sentence-transformers--*'
    ]
    
    total_removed = 0
    all_success = True
    messages = []
    
    for pattern in patterns_to_clear:
        for item in model_dir.glob(pattern):
            try:
                if item.is_dir():
                    size_before = get_directory_size(item)
                    shutil.rmtree(item)
                    total_removed += 1
                    messages.append(f"Removed {item.name} ({format_size(size_before)})")
            except Exception as e:
                all_success = False
                messages.append(f"Failed to remove {item.name}: {str(e)}")
    
    if total_removed == 0:
        return True, 0, "No embedding models found to clear"
    
    message = f"Cleared {total_removed} embedding model(s). " + "; ".join(messages)
    return all_success, total_removed, message


def clear_faiss_indexes() -> Tuple[bool, int, str]:
    faiss_dir = settings.FAISS_INDEX_PATH
    return clear_directory(faiss_dir, "FAISS indexes", "*")


def clear_schema_cache() -> Tuple[bool, int, str]:
    schema_cache_dir = settings.MODEL_CACHE_DIR / 'schema_cache'
    return clear_directory(schema_cache_dir, "Schema cache", "*.pkl")


def clear_huggingface_cache() -> Tuple[bool, int, str]:
    hf_cache_patterns = [
        'models--*',
        'transformers--*',
        'datasets--*'
    ]
    
    model_dir = settings.MODEL_CACHE_DIR
    total_removed = 0
    all_success = True
    messages = []
    
    for pattern in hf_cache_patterns:
        for item in model_dir.glob(pattern):
            try:
                if item.is_dir():
                    size_before = get_directory_size(item)
                    shutil.rmtree(item)
                    total_removed += 1
                    messages.append(f"Removed {item.name} ({format_size(size_before)})")
            except Exception as e:
                all_success = False
                messages.append(f"Failed to remove {item.name}: {str(e)}")
    
    if total_removed == 0:
        return True, 0, "No HuggingFace cache found to clear"
    
    message = f"Cleared {total_removed} HuggingFace cache item(s). " + "; ".join(messages)
    return all_success, total_removed, message


def clear_all_models() -> Dict[str, Tuple[bool, int, str]]:
    results = {}
    
    results['embedding_models'] = clear_embedding_models()
    results['faiss_indexes'] = clear_faiss_indexes()
    results['schema_cache'] = clear_schema_cache()
    results['huggingface_cache'] = clear_huggingface_cache()
    
    return results


def print_results(results: Dict[str, Tuple[bool, int, str]], verbose: bool = False):
    print("\n" + "="*60)
    print("Model Clearing Results")
    print("="*60)
    
    total_items = 0
    total_success = 0
    
    for name, (success, count, message) in results.items():
        status = "✓" if success else "✗"
        print(f"\n{status} {name.replace('_', ' ').title()}:")
        print(f"   Items removed: {count}")
        if verbose or not success:
            print(f"   {message}")
        total_items += count
        if success:
            total_success += 1
    
    print("\n" + "-"*60)
    print(f"Total items removed: {total_items}")
    print(f"Successful operations: {total_success}/{len(results)}")
    print("="*60 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description='Clear Retify model files, FAISS indexes, and caches',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python clear_models.py --all
  python clear_models.py --embedding-models --faiss-indexes
  python clear_models.py --schema-cache
        """
    )
    
    parser.add_argument(
        '--all',
        action='store_true',
        help='Clear all models, indexes, and caches'
    )
    
    parser.add_argument(
        '--embedding-models',
        action='store_true',
        help='Clear embedding models (sentence-transformers)'
    )
    
    parser.add_argument(
        '--faiss-indexes',
        action='store_true',
        help='Clear FAISS indexes'
    )
    
    parser.add_argument(
        '--schema-cache',
        action='store_true',
        help='Clear schema detection cache'
    )
    
    parser.add_argument(
        '--huggingface-cache',
        action='store_true',
        help='Clear HuggingFace cache directories'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Show detailed messages'
    )
    
    parser.add_argument(
        '--yes', '-y',
        action='store_true',
        help='Skip confirmation prompt'
    )
    
    args = parser.parse_args()
    
    if not any([args.all, args.embedding_models, args.faiss_indexes, 
                args.schema_cache, args.huggingface_cache]):
        parser.print_help()
        return
    
    if args.all:
        print("This will clear ALL models, FAISS indexes, and caches.")
        print("Models will need to be re-downloaded on next use.")
    else:
        actions = []
        if args.embedding_models:
            actions.append("embedding models")
        if args.faiss_indexes:
            actions.append("FAISS indexes")
        if args.schema_cache:
            actions.append("schema cache")
        if args.huggingface_cache:
            actions.append("HuggingFace cache")
        print(f"This will clear: {', '.join(actions)}")
    
    if not args.yes:
        response = input("\nAre you sure? (yes/no): ").strip().lower()
        if response not in ['yes', 'y']:
            print("Cancelled.")
            return
    
    results = {}
    
    if args.all:
        results = clear_all_models()
    else:
        if args.embedding_models:
            results['embedding_models'] = clear_embedding_models()
        if args.faiss_indexes:
            results['faiss_indexes'] = clear_faiss_indexes()
        if args.schema_cache:
            results['schema_cache'] = clear_schema_cache()
        if args.huggingface_cache:
            results['huggingface_cache'] = clear_huggingface_cache()
    
    print_results(results, verbose=args.verbose)
    
    if all(success for success, _, _ in results.values()):
        print("All operations completed successfully!")
    else:
        print("Some operations had errors. Check the output above.")


if __name__ == '__main__':
    main()

