import py_compile, os; errors=[];
for r,d,f in os.walk('.'): d[:]=[x for x in d if x not in ('.venv','frontend','__pycache__')]; [errors.append(p) if (lambda p: (py_compile.compile(p,doraise=True),False)[1])(os.path.join(r,x)) else None for x in f if x.endswith('.py')]
