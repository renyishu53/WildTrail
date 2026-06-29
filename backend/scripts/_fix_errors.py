"""批量增强前端错误提示"""
import os, re

fixes = 0
for root, _, files in os.walk('views'):
    for f in files:
        if not f.endswith('.vue'):
            continue
        path = os.path.join(root, f)
        with open(path, 'r', encoding='utf-8') as fh:
            content = fh.read()
        original = content

        content = re.sub(
            r"ElMessage\.error\('([^']+)'\)",
            r"ElMessage.error(e.response?.data?.msg || e.message || '\1')",
            content
        )

        if content != original:
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write(content)
            print(f'  Fixed: {path}')
            fixes += 1
print(f'Total fixed: {fixes}')
