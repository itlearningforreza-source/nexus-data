from app.services.formula_engine import FormulaParser
parser = FormulaParser()
ast = parser.parse("=1+2")
print("AST:", ast.type, ast.value)
print("Children:", len(ast.children))
for c in ast.children:
    print("  Child:", c.type, c.value)
