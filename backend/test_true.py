from app.services.formula_engine import FormulaParser
parser = FormulaParser()
tokens = parser._tokenize("TRUE")
print(tokens)
