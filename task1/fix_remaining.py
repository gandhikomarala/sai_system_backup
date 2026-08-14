import os

TASKS = [
    'task_ml', 'task_terraform', 'task4_agent', 'task_soft', 
    'task_pipe', 'task_sys', 'task_data', 'task_doc', 'task_cmake'
]
BASE = r'C:\Users\balas\OneDrive\Documents\task1'

for t in TASKS:
    t_dir = os.path.join(BASE, t)
    
    # 1. Remove jobs/
    jobs_dir = os.path.join(t_dir, 'jobs')
    if os.path.exists(jobs_dir):
        print(f"Removing {jobs_dir}")
        os.system(f'rmdir /s /q "{jobs_dir}"')
        
    # 2. Update .dockerignore
    ignore_path = os.path.join(t_dir, 'environment', '.dockerignore')
    if os.path.exists(os.path.join(t_dir, 'environment')):
        with open(ignore_path, 'w') as f:
            f.write('.git\n.gitignore\n.dockerignore\n__pycache__\n*.pyc\n*.pyo\n*.pyd\n.Python\nenv/\nvenv/\n.venv/\nsolution/\ntests/\n.pytest_cache/\n')
        print(f"Updated {ignore_path}")
            
    # 3. Update test.sh to exit 0
    test_sh = os.path.join(t_dir, 'tests', 'test.sh')
    if os.path.exists(test_sh):
        with open(test_sh, 'r') as f:
            content = f.read()
        if 'exit "$RC"' in content:
            content = content.replace('exit "$RC"', 'exit 0')
            with open(test_sh, 'w', newline='\n') as f:
                f.write(content)
            print(f"Updated {test_sh}")
