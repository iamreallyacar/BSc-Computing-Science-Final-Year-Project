import subprocess
import os

print("Running with fake data...")
result = subprocess.run(
    ["venv/bin/python", "-m", "Backend.main", "--limit", "1", "--fake"],
    cwd="/home/amia/1-GitHub-Projects/BSc-Computing-Science-Final-Year-Project/Implementation",
    capture_output=True,
    text=True
)
print("STDOUT:")
print(result.stdout)
print("STDERR:")
print(result.stderr)
