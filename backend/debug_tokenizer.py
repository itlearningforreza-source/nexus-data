from app.services.formula_engine import FormulaParser
parser = FormulaParser()
tokens = parser._tokenize("1+2")
for t in tokens:
    print(t)
