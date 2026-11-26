from app.services.formula_engine import FormulaParser
parser = FormulaParser()
parser.formula = "1+2"
parser.tokens = parser._tokenize("1+2")
parser.pos = 0
print("Tokens:", parser.tokens)
print("Initial pos:", parser.pos)
node = parser._parse_expression(0)
print("After parse_expression, pos:", parser.pos)
print("Remaining tokens:", parser.tokens[parser.pos:])
print("Node:", node.type, node.value)
