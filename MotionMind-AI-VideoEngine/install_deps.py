"""Helper script to install dependencies and report results."""
import subprocess
import sys

packages = [
    "httpx",
    "pydantic>=2.7.0",
    "pydantic-settings>=2.3.0",
    "python-dotenv",
    "pytest>=8.2.0",
    "pytest-asyncio>=0.23.7",
    "psutil",
    "anyio",
    "rich>=13.7.1",
]

print(f"Python: {sys.version}")
print(f"Executable: {sys.executable}")
print("Installing packages...")

result = subprocess.run(
    [sys.executable, "-m", "pip", "install"] + packages,
    capture_output=False,
)

print(f"\nExit code: {result.returncode}")
print("\nInstalled packages:")
subprocess.run([sys.executable, "-m", "pip", "list"])
