import os

TASKS = [
    'task_ml', 'task_terraform', 'task4_agent', 'task_soft', 
    'task_pipe', 'task_sys', 'task_data', 'task_doc', 'task_cmake'
]
BASE = r'C:\Users\balas\OneDrive\Documents\task1'

for t in TASKS:
    t_dir = os.path.join(BASE, t)
    test_sh = os.path.join(t_dir, 'tests', 'test.sh')
    if os.path.exists(test_sh):
        with open(test_sh, 'r') as f:
            content = f.read()
        content = content.replace('echo "1" >', 'echo 1 >')
        content = content.replace('echo "0" >', 'echo 0 >')
        with open(test_sh, 'w', newline='\n') as f:
            f.write(content)
