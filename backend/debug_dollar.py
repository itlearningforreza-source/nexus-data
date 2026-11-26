from app.services.formula_engine import FormulaParser
parser = FormulaParser()
print("=== $A$1 ===")
tokens = parser._tokenize("$A$1")
for t in tokens:
    print(t)
print("=== $A1 ===")
tokens = parser._tokenize("$A1")
for t in tokens:
    print(t)
print("=== A$1 ===")
tokens = parser._tokenize("A$1")
for t in tokens:
    print(t)
