from Backend.data_manager import DataManager
import os
import sys

# Add the Implementation directory to sys.path
sys.path.append(os.getcwd())

def main():
    print("Regenerating statistics.json...")
    path = DataManager.export_statistics_report()
    if path:
        print(f"Success! Stats saved to {path}")
    else:
        print("Failed to generate stats.")

if __name__ == "__main__":
    main()
