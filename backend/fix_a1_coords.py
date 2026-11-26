import re

with open("/home/rezaahmadkhairuddin/alat olah data/nexus-data/backend/app/services/formula_engine.py", "r") as f:
    content = f.read()

old = """    def _a1_to_coords(self, a1: str) -> tuple[int, int]:
        """Convert A1 reference to 0-indexed (row, col)."""
        match = re.match(r'^([A-Z]+)(\\d+)$', a1.upper())
        if not match:
            raise FormulaError("#REF!", f"Invalid reference: {a1}")
        col_str, row_str = match.groups()
        col = 0
        for ch in col_str:
            col = col * 26 + (ord(ch) - ord('A') + 1)
        col -= 1
        row = int(row_str) - 1
        if row < 0 or col < 0:
            raise FormulaError("#REF!", f"Invalid reference: {a1}")
        return row, col"""

new = """    def _a1_to_coords(self, a1: str) -> tuple[int, int]:
        """Convert A1 reference to 0-indexed (row, col). Handles $ for absolute references."""
        # Remove $ signs for parsing
        a1_clean = a1.replace('$', '')
        match = re.match(r'^([A-Z]+)(\\d+)$', a1_clean.upper())
        if not match:
            raise FormulaError("#REF!", f"Invalid reference: {a1}")
        col_str, row_str = match.groups()
        col = 0
        for ch in col_str:
            col = col * 26 + (ord(ch) - ord('A') + 1)
        col -= 1
        row = int(row_str) - 1
        if row < 0 or col < 0:
            raise FormulaError("#REF!", f"Invalid reference: {a1}")
        return row, col"""

content = content.replace(old, new)

with open("/home/rezaahmadkhairuddin/alat olah data/nexus-data/backend/app/services/formula_engine.py", "w") as f:
    f.write(content)

print("Fixed")
