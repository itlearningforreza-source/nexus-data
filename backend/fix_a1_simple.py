with open("/home/rezaahmadkhairuddin/alat olah data/nexus-data/backend/app/services/formula_engine.py", "r") as f:
    lines = f.readlines()

# Find the _a1_to_coords method and replace it
new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    if "def _a1_to_coords(self, a1: str) -> tuple[int, int]:" in line:
        # Replace this method
        new_lines.append("    def _a1_to_coords(self, a1: str) -> tuple[int, int]:
")
        new_lines.append('        """Convert A1 reference to 0-indexed (row, col). Handles $ for absolute references."""
')
        new_lines.append("        # Remove $ signs for parsing
")
        new_lines.append("        a1_clean = a1.replace('$', '')
")
        new_lines.append("        match = re.match(r'^([A-Z]+)(\\d+)$', a1_clean.upper())
")
        new_lines.append("        if not match:
")
        new_lines.append("            raise FormulaError("#REF!", f"Invalid reference: {a1}")
")
        new_lines.append("        col_str, row_str = match.groups()
")
        new_lines.append("        col = 0
")
        new_lines.append("        for ch in col_str:
")
        new_lines.append("            col = col * 26 + (ord(ch) - ord('A') + 1)
")
        new_lines.append("        col -= 1
")
        new_lines.append("        row = int(row_str) - 1
")
        new_lines.append("        if row < 0 or col < 0:
")
        new_lines.append("            raise FormulaError("#REF!", f"Invalid reference: {a1}")
")
        new_lines.append("        return row, col
")
        # Skip the old method lines
        i += 1
        while i < len(lines) and not lines[i].strip().startswith("class ") and not lines[i].strip().startswith("def ") and lines[i].strip() != "":
            i += 1
        continue
    new_lines.append(line)
    i += 1

with open("/home/rezaahmadkhairuddin/alat olah data/nexus-data/backend/app/services/formula_engine.py", "w") as f:
    f.writelines(new_lines)

print("Fixed _a1_to_coords")
