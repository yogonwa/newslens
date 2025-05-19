import json
from pathlib import Path

# Split all failures_batch_1.json through failures_batch_11.json
for i in range(1, 12):
    input_file = Path(f"failures_batch_{i}.json")
    output_file_a = Path(f"failures_batch_{i}A.json")
    output_file_b = Path(f"failures_batch_{i}B.json")

    if not input_file.exists():
        print(f"File not found: {input_file}")
        continue

    with open(input_file, "r") as f:
        data = json.load(f)

    mid = len(data) // 2

    with open(output_file_a, "w") as f:
        json.dump(data[:mid], f, indent=2)

    with open(output_file_b, "w") as f:
        json.dump(data[mid:], f, indent=2)

    print(f"Split {input_file} into {output_file_a} ({mid} records) and {output_file_b} ({len(data) - mid} records)") 