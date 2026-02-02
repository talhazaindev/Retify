import argparse
import shutil
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from app.core.config import get_settings
settings = get_settings()

def delete_database_files():
    deleted = []
    jobs_db = Path('data/jobs.db')
    if jobs_db.exists():
        jobs_db.unlink()
        deleted.append('jobs.db')
        print(f'  ✓ Deleted {jobs_db}')
    warehouse_db = Path('data/warehouse.db')
    if warehouse_db.exists():
        warehouse_db.unlink()
        deleted.append('warehouse.db')
        print(f'  ✓ Deleted {warehouse_db}')
    warehouse_wal = Path('data/warehouse.db.wal')
    if warehouse_wal.exists():
        warehouse_wal.unlink()
        deleted.append('warehouse.db.wal')
        print(f'  ✓ Deleted {warehouse_wal}')
    return deleted

def clear_directory(directory: Path, description: str, keep_structure: bool=True):
    if not directory.exists():
        print(f'  ⚠ {description} directory does not exist: {directory}')
        return 0
    deleted_count = 0
    total_size = 0
    for item in directory.iterdir():
        if item.is_file():
            size = item.stat().st_size
            item.unlink()
            deleted_count += 1
            total_size += size
        elif item.is_dir():
            size = get_dir_size(item)
            shutil.rmtree(item)
            deleted_count += 1
            total_size += size
    if deleted_count > 0:
        size_mb = total_size / (1024 * 1024)
        print(f'  ✓ Cleared {description}: {deleted_count} items ({size_mb:.2f} MB)')
    else:
        print(f'  ℹ {description} is already empty')
    return deleted_count

def get_dir_size(path: Path) -> int:
    total = 0
    try:
        for item in path.rglob('*'):
            if item.is_file():
                total += item.stat().st_size
    except Exception:
        pass
    return total

def clear_uploads():
    return clear_directory(settings.UPLOAD_DIR, 'Uploaded files')

def clear_processed():
    return clear_directory(settings.PROCESSED_DIR, 'Processed files')

def clear_output():
    return clear_directory(settings.OUTPUT_DIR, 'Output files')

def clear_faiss_indexes():
    return clear_directory(settings.FAISS_INDEX_PATH, 'FAISS indexes')

def clear_model_cache():
    return clear_directory(settings.MODEL_CACHE_DIR, 'Model cache')

def main():
    parser = argparse.ArgumentParser(description='Clean up Retify data: databases, files, cache, and models')
    parser.add_argument('--all', action='store_true', help='Clear everything including model cache (models will need to be re-downloaded)')
    parser.add_argument('--models-only', action='store_true', help='Clear only model cache')
    parser.add_argument('--yes', action='store_true', help='Skip confirmation prompt')
    args = parser.parse_args()
    print('=' * 60)
    print('🧹 Retify Cleanup Script')
    print('=' * 60)
    print()
    if args.models_only:
        print('Clearing model cache only...')
        print()
        deleted = clear_model_cache()
        print()
        print(f'✅ Model cache cleared: {deleted} items deleted')
        return
    print('This will delete:')
    print('  • All job records (jobs.db)')
    print('  • All warehouse data (warehouse.db)')
    print('  • All uploaded files')
    print('  • All processed files')
    print('  • All output files')
    print('  • All FAISS indexes')
    if args.all:
        print('  • Model cache (models will need to be re-downloaded)')
    else:
        print('  • Model cache (skipped - use --all to include)')
    print()
    if not args.yes:
        response = input('Are you sure you want to continue? (yes/no): ').strip().lower()
        if response not in ['yes', 'y']:
            print('❌ Cleanup cancelled.')
            return
    print()
    print('Starting cleanup...')
    print()
    total_deleted = 0
    print('📊 Deleting database files...')
    db_files = delete_database_files()
    total_deleted += len(db_files)
    print()
    print('📁 Clearing uploaded files...')
    total_deleted += clear_uploads()
    print()
    print('📁 Clearing processed files...')
    total_deleted += clear_processed()
    print()
    print('📁 Clearing output files...')
    total_deleted += clear_output()
    print()
    print('📁 Clearing FAISS indexes...')
    total_deleted += clear_faiss_indexes()
    print()
    if args.all:
        print('📁 Clearing model cache...')
        total_deleted += clear_model_cache()
        print()
    print('=' * 60)
    print('✅ Cleanup Complete!')
    print('=' * 60)
    print(f'Total items deleted: {total_deleted}')
    print()
    if not args.all:
        print('💡 Tip: Use --all flag to also clear model cache')
        print('   (Note: Models will need to be re-downloaded on next use)')
    print()
    print('Next steps:')
    print('  1. Restart the backend server')
    print('  2. Upload new files to start fresh')
    print()
if __name__ == '__main__':
    main()