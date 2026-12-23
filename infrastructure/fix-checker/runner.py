"""Validate and test one pure educational function, in a short-lived process."""
import ast
import json
import math
import resource
import sys

resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2, 128 * 1024**2))
source = json.load(sys.stdin)['source']
if not isinstance(source, str) or len(source) > 16000:
    raise ValueError('Source exceeds the managed demo scope')
tree = ast.parse(source)
allowed = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.If, ast.Compare,
           ast.BoolOp, ast.BinOp, ast.UnaryOp, ast.Name, ast.Load, ast.Store, ast.Constant,
           ast.Expr, ast.Raise, ast.Call, ast.Assign, ast.Add, ast.Sub, ast.Mult, ast.Div,
           ast.Mod, ast.USub, ast.UAdd, ast.Not, ast.And, ast.Or, ast.Lt, ast.LtE, ast.Gt,
           ast.GtE, ast.Eq, ast.NotEq)
if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
    raise ValueError('Exactly one function is permitted')
function = tree.body[0]
if function.name != 'discounted_total' or function.decorator_list or function.args.defaults:
    raise ValueError('Only the managed discounted_total function is permitted')
for node in ast.walk(tree):
    if not isinstance(node, allowed):
        raise ValueError('Unsupported syntax in managed demo')
    if isinstance(node, ast.Name) and node.id.startswith('_'):
        raise ValueError('Private names are forbidden')
    if isinstance(node, ast.Call) and (not isinstance(node.func, ast.Name) or node.func.id not in {'round','min','max','abs','ValueError'}):
        raise ValueError('Only pure allowlisted calls are permitted')
namespace = {'__builtins__': {'round':round,'min':min,'max':max,'abs':abs,'ValueError':ValueError}}
exec(compile(tree, '<managed-pricing>', 'exec'), namespace)
f = namespace['discounted_total']
cases = [(100,0,100),(100,.2,80),(100,1,0),(0,.3,0),(49.99,.1,44.99),
         (100,-.1,'ValueError'),(100,1.1,'ValueError'),(-1,.1,'ValueError')]
results = []
for subtotal, discount, expected in cases:
    try:
        value = f(subtotal, discount)
        passed = isinstance(expected,(int,float)) and isinstance(value,(int,float)) and math.isclose(value, expected, abs_tol=1e-8)
    except ValueError:
        value = 'ValueError'; passed = expected == value
    except Exception as error:
        value = type(error).__name__; passed = False
    results.append({'subtotal':subtotal,'discount':discount,'expected':expected,'actual':value,'passed':passed})
print(json.dumps({'passed':all(r['passed'] for r in results),'checks':results}))
