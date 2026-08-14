import os
import shutil
import zipfile

task_mappings = [
    ("task_ml", "debug-go-mlflow-migration"),
    ("task_terraform", "harden-terraform-defaults-go-worker"),
    ("task4_agent", "harden-fastify-oci-trust-worker"),
    ("task_soft", "migrate-compose-release-val-c-service"),
    ("task_pipe", "implement-bounded-fanout-maven"),
    ("task_sys", "reconcile-homebrew-formula-deps-git-tags-c"),
    ("task_data", "recover-pnpm-ndjson-telemetry-python-linkage"),
    ("task_doc", "recover-polars-backed-log-storage-engine"),
    ("task_cmake", "repair-cmake-cpp-polygon-nesting-audit-pipeline")
]

base_dir = r"C:\Users\balas\OneDrive\Documents\task1"
downloads_dir = r"C:\Users\balas\Downloads"

print("=================================================================")
print("          PACKAGING ALL 9 PORTFOLIO TASKS INTO ZIP ARCHIVES       ")
print("=================================================================")

for folder, zip_name in task_mappings:
    src_dir = os.path.join(base_dir, folder)
    out_zip_downloads = os.path.join(downloads_dir, f"{zip_name}.zip")
    out_zip_local = os.path.join(base_dir, f"{zip_name}.zip")
    out_zip_folder = os.path.join(base_dir, f"{folder}.zip")
    
    if not os.path.exists(src_dir):
        print(f"Skipping {folder}: Source directory not found.")
        continue

    # Create zip cleanly excluding jobs, venv, pycache
    def zip_dir(target_zip):
        with zipfile.ZipFile(target_zip, 'w', zipfile.ZIP_DEFLATED) as z:
            for root, dirs, files in os.walk(src_dir):
                # Filter out heavy cache dirs
                dirs[:] = [d for d in dirs if d not in ('jobs', 'venv', '__pycache__', '.pytest_cache', '.git')]
                for file in files:
                    if file.endswith('.pyc'):
                        continue
                    full_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_path, src_dir)
                    z.write(full_path, rel_path)

    zip_dir(out_zip_downloads)
    shutil.copy2(out_zip_downloads, out_zip_local)
    shutil.copy2(out_zip_downloads, out_zip_folder)
    
    size_mb = os.path.getsize(out_zip_downloads) / (1024 * 1024)
    print(f"[SUCCESS] Packaged {folder} -> {zip_name}.zip ({size_mb:.2f} MB)")

print("=================================================================")
print("                   ALL 9 TASKS PACKAGED SUCCESSFULLY              ")
print("=================================================================")
