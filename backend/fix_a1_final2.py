with open("app/services/formula_engine.py", "r") as f:
    lines = f.readlines()

# Find and replace the _a1_to_coords method
new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    if "def _a1_to_coords(self, a1: str) -> tuple[int, int]:" in line:
        # Replace this method
        new_method = [
            "    def _a1_to_coords(self, a1: str) -> tuple[int, int]:\n",
            '        """Convert A1 reference to 0-indexed (row, col). Handles $ for absolute references."""\n',
            "        # Remove $ signs for parsing\n",
            "        a1_clean = a1.replace('$', '')\n",
            "        match = re.match(r'^([A-Z]+)(\\d+)$', a1_clean.upper())\n",
            "        if not match:\n",
            "            raise FormulaError("#REF!", f"Invalid reference: {a1}")\n",
            "        col_str, row_str = match.groups()\n",
            "        col = 0\n",
            "        for ch in col_str:\n",
            "            col = col * 26 + (ord(ch) - ord('A') + 1)\n",
            "        col -= 1\n",
            "        row = int(row_str) - 1\n",
            "        if row < 0 or col < 0:\n",
            "            raise FormulaError("#REF!", f"Invalid reference: {a1}")\n",
            "        return row, col\n"
        ]
        new_lines.extend(new_method)
        # Skip the old method lines
        i += 1
        while i < len(lines) and (lines[i].strip() != "" and not lines[i].strip().startswith("class ") and not lines[i].strip().startswith("def ") and "class FunctionHandler" not in lines[i]):
            i += 1
        continue
    new_lines.append(line)
    i += 1

with open("app/services/formula_engine.py", "w") as f:
    f.writelines(new_lines)

print("Fixed _a1_to_coords")
