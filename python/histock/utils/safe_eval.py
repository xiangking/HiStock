
import ast
import operator
import logging

logger = logging.getLogger(__name__)

class SafeEvaluator:
    """
    A safe evaluator for mathematical formulas and factor expressions.
    Uses Python's AST to parse and execute expressions in a restricted environment.
    """

    def __init__(self):
        # Whitelisted operators
        self.bin_ops = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.FloorDiv: operator.floordiv,
            ast.Mod: operator.mod,
            ast.Pow: operator.pow,
            ast.BitXor: operator.xor,
            ast.BitOr: operator.or_,
            ast.BitAnd: operator.and_,
        }
        
        self.unary_ops = {
            ast.UAdd: operator.pos,
            ast.USub: operator.neg,
            ast.Not: operator.not_,
            ast.Invert: operator.invert,
        }
        
        self.compare_ops = {
            ast.Eq: operator.eq,
            ast.NotEq: operator.ne,
            ast.Lt: operator.lt,
            ast.LtE: operator.le,
            ast.Gt: operator.gt,
            ast.GtE: operator.ge,
        }
        
        self.bool_ops = {
            ast.And: lambda a, b: a and b,
            ast.Or: lambda a, b: a or b,
        }

    def eval(self, formula: str, context: dict) -> any:
        """
        Evaluate a formula using the provided context.
        
        Args:
            formula: The formula string to evaluate.
            context: A dictionary of variables and functions available to the formula.
            
        Returns:
            The result of the evaluation.
            
        Raises:
            ValueError: If the formula contains disallowed operations or syntax.
            SyntaxError: If the formula is invalid Python syntax.
        """
        if not formula or not isinstance(formula, str):
            raise ValueError("Formula must be a non-empty string")

        try:
            # Parse the formula into an AST
            tree = ast.parse(formula, mode='eval')
        except SyntaxError as e:
            raise SyntaxError(f"Invalid formula syntax: {e}")

        return self._eval_node(tree.body, context)

    def _eval_node(self, node, context):
        """Recursively evaluate an AST node."""
        
        # Literal values (numbers, strings, booleans, None)
        if isinstance(node, ast.Constant):
            return node.value
        
        # Variable Lookups
        elif isinstance(node, ast.Name):
            if node.id in context:
                return context[node.id]
            # Also check if it's a constant like True/False which might be in builtins but we are strict
            if node.id == "True": return True
            if node.id == "False": return False
            if node.id == "None": return None
            raise ValueError(f"Unknown variable: '{node.id}'")

        # Binary Operations (a + b, a * b)
        elif isinstance(node, ast.BinOp):
            op_type = type(node.op)
            if op_type not in self.bin_ops:
                raise ValueError(f"Unsupported binary operator: {op_type.__name__}")
            left = self._eval_node(node.left, context)
            right = self._eval_node(node.right, context)
            return self.bin_ops[op_type](left, right)

        # Unary Operations (-a, not a)
        elif isinstance(node, ast.UnaryOp):
            op_type = type(node.op)
            if op_type not in self.unary_ops:
                raise ValueError(f"Unsupported unary operator: {op_type.__name__}")
            operand = self._eval_node(node.operand, context)
            return self.unary_ops[op_type](operand)

        # Comparisons (a > b, a == b)
        elif isinstance(node, ast.Compare):
            left = self._eval_node(node.left, context)
            if len(node.ops) == 1:
                # Optimized path for single comparison (common case) to support Series
                op_type = type(node.ops[0])
                if op_type not in self.compare_ops:
                    raise ValueError(f"Unsupported comparison operator: {op_type.__name__}")
                right = self._eval_node(node.comparators[0], context)
                return self.compare_ops[op_type](left, right)
            
            # Chained comparisons (a < b < c)
            # Make sure we don't accidentally evaluate truthiness of Series
            curr = left
            result = True # For scalar logic
            # Note: Chained comparison with Series in standard Python eval() raises ValueError
            # e.g. eval("s1 < s2 < s3") -> ValueError.
            # So we can just strictly follow Python logic which will likely raise ValueError if inputs are Series.
            # That is acceptable behavior (users should write (s1 < s2) & (s2 < s3)).
            
            for op, comparator in zip(node.ops, node.comparators):
                op_type = type(op)
                if op_type not in self.compare_ops:
                    raise ValueError(f"Unsupported comparison operator: {op_type.__name__}")
                right = self._eval_node(comparator, context)
                
                comp_res = self.compare_ops[op_type](curr, right)
                
                # If we are in scalar land, we short circuit
                if isinstance(comp_res, bool):
                    if not comp_res:
                        return False
                elif hasattr(comp_res, 'all'): # Series/Array
                     # We cannot short-circuit or even logically combine easily in this generic framework without knowing it's AND
                     # Standard python `eval` raises ValueError here. We will replicate strictly or just fail.
                     # Let's try to proceed without short circuiting if it's not False-y?
                     # No, relying on truthiness of Series is the error.
                     # So we'll validly crash just like Python eval does.
                     if not comp_res: # This Line Will Crash for Series, which is expected for chained comparison
                         return False
                
                curr = right
            return True

        # Boolean Operations (a and b, a or b)
        elif isinstance(node, ast.BoolOp):
            op_type = type(node.op)
            if op_type not in self.bool_ops:
                 raise ValueError(f"Unsupported boolean operator: {op_type.__name__}")
            
            # Hybrid evaluation:
            # 1. Scalar Short-circuiting: If current result decides the outcome, return immediately.
            # 2. Series Element-wise: If Series encountered, switch to bitwise ops & disable short-circuit.
            
            values = node.values
            result = self._eval_node(values[0], context)
            
            for i in range(1, len(values)):
                # Check if we should short-circuit (Only if result is Scalar)
                # pandas Series has 'any'/'all' but bool(Series) raises ValueError
                is_series = hasattr(result, 'all') or hasattr(result, 'shape')
                
                if not is_series:
                    # Scalar logic
                    if op_type == ast.And:
                        if not result: # Short-circuit False
                            return result
                    elif op_type == ast.Or:
                        if result: # Short-circuit True
                            return result
                
                # Evaluate next operand
                val = self._eval_node(values[i], context)
                is_next_series = hasattr(val, 'all') or hasattr(val, 'shape')
                
                # If either is Series, use Bitwise Logic (effectively 'and' -> '&', 'or' -> '|')
                if is_series or is_next_series:
                     if op_type == ast.And:
                         # Use bitwise & for element-wise logical AND
                         # If one is scalar bool, numpy/pandas usually handles it (False & Series -> All False)
                         result = result & val 
                     elif op_type == ast.Or:
                         result = result | val
                else:
                     # Standard Scalar Logic
                     if op_type == ast.And:
                         result = result and val
                     elif op_type == ast.Or:
                         result = result or val
            
            return result

        # Function Calls
        elif isinstance(node, ast.Call):
            func = self._eval_node(node.func, context)
            if not callable(func):
                 func_id = getattr(node.func, 'id', 'Expression')
                 raise ValueError(f"'{func_id}' is not callable")
            
            args = [self._eval_node(arg, context) for arg in node.args]
            keywords = {kw.arg: self._eval_node(kw.value, context) for kw in node.keywords}
            
            return func(*args, **keywords)

        # Disallow everything else (Attribute access, Subscript, Import, etc.)
        else:
            raise ValueError(f"Unsupported syntax: {type(node).__name__}")
