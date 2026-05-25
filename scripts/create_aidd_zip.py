# AIDD 平台完整可下载 ZIP 包生成（含示例数据 + Codex 调用示例 + 小白操作手册）
import os
import zipfile

# 平台目录结构
structure = [
    'AIDD_Platform/',
    'AIDD_Platform/templates/',
    'AIDD_Platform/static/',
    'AIDD_Platform/modules/',
    'AIDD_Platform/obsidian_vault/',
    'AIDD_Platform/data/',
    'AIDD_Platform/example_papers/',
    'AIDD_Platform/manual/'
]

# 创建目录
for folder in structure:
    os.makedirs(folder, exist_ok=True)

# 添加核心文件及示例数据
files_content = {
    'AIDD_Platform/requirements.txt': 'flask\nopenai\npandas\npyzotero\nrdkit-pypi\ntorch\ndiffusers\npymupdf\n',

    # 网页前端
    'AIDD_Platform/templates/index.html': """
<!DOCTYPE html>
<html>
<head>
    <title>AIDD 科研平台</title>
    <link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.5.2/css/bootstrap.min.css">
</head>
<body class="p-4">
<h2>AIDD 全自动科研平台</h2>
<form action="/run_pipeline" method="post">
    <div class="form-group">
        <label>从 Zotero 获取文献数量</label>
        <input type="number" name="num_papers" value="5" class="form-control">
    </div>
    <button type="submit" class="btn btn-primary">运行全流程</button>
</form>
</body>
</html>
""",

    # Flask 主程序示例，包含Codex调用示例
    'AIDD_Platform/app.py': """
from flask import Flask, render_template, request
from modules.zotero_module import ZoteroHandler
from modules.gpt_module import GPTHandler
from modules.molecule_module import MoleculeHandler
from modules.obsidian_module import ObsidianHandler

app = Flask(__name__)

# 填入你的 API Key
ZOTERO_LIBRARY_ID = '你的ZoteroLibraryID'
ZOTERO_API_KEY = '你的ZoteroAPIKey'
OPENAI_KEY = '你的OpenAIKey'
VAULT_PATH = './obsidian_vault'

zotero = ZoteroHandler(ZOTERO_LIBRARY_ID, ZOTERO_API_KEY)
gpt = GPTHandler(OPENAI_KEY)
mol_handler = MoleculeHandler()
obsidian = ObsidianHandler(VAULT_PATH)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/run_pipeline', methods=['POST'])
def run_pipeline():
    num = int(request.form.get('num_papers',5))
    papers = zotero.fetch_recent_papers(limit=num)
    for paper in papers:
        # GPT分析示例
        summary_targets = gpt.analyze_paper(paper['title'], paper['abstract'])
        smiles_list = gpt.generate_candidate_smiles(summary_targets)
        mols = [mol_handler.smiles_to_mol(s) for s in smiles_list]
        mols_filtered = mol_handler.filter_candidates(mols)
        obsidian.save_note(paper['title'], summary_targets, mols_filtered, smiles_list)
    return f'已生成 {len(papers)} 篇文献笔记及候选分子'

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
""",

    # 后端模块示例 + Codex调用示例
    'AIDD_Platform/modules/zotero_module.py': """
from pyzotero import zotero
class ZoteroHandler:
    def __init__(self, library_id, api_key):
        self.zot = zotero.Zotero(library_id, 'user', api_key)
    def fetch_recent_papers(self, limit=5):
        items = self.zot.top(limit=limit)
        papers = []
        for item in items:
            papers.append({'title': item['data'].get('title','No Title'),
                           'abstract': item['data'].get('abstractNote','')})
        return papers
""",

    'AIDD_Platform/modules/gpt_module.py': """
from openai import OpenAI
class GPTHandler:
    def __init__(self, api_key):
        self.client = OpenAI(api_key=api_key)

    def analyze_paper(self, title, abstract):
        prompt = f"作为BNCT药物研发专家，总结文献创新点并提取靶点。文献标题: {title}, 摘要: {abstract}"
        response = self.client.chat.completions.create(model='gpt-4o-mini', messages=[{'role':'user','content':prompt}])
        return response.choices[0].message.content

    def generate_candidate_smiles(self, target):
        prompt = f"生成3个含硼候选分子的SMILES, 针对靶点 {target}" 
        response = self.client.chat.completions.create(model='gpt-4o-mini', messages=[{'role':'user','content':prompt}])
        return [s.strip() for s in response.choices[0].message.content.split('\n') if s.strip()]
""",

    'AIDD_Platform/modules/molecule_module.py': """
from rdkit import Chem
from rdkit.Chem import AllChem
class MoleculeHandler:
    def smiles_to_mol(self, smiles):
        mol = Chem.MolFromSmiles(smiles)
        if mol: AllChem.EmbedMolecule(mol)
        return mol
    def filter_candidates(self, mols):
        return [m for m in mols if m and sum(1 for a in m.GetAtoms() if a.GetSymbol()=='B')>=2]
""",

    'AIDD_Platform/modules/obsidian_module.py': """
import os
from rdkit import Chem
class ObsidianHandler:
    def __init__(self, vault_path):
        self.vault_path = vault_path
    def save_note(self, title, summary_targets, mols, smiles_list):
        filepath = os.path.join(self.vault_path, f"{title}.md")
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"# {title}\n\n")
            f.write("## 文献总结 & 靶点\n")
            f.write(summary_targets + "\n\n")
            f.write("## 候选分子 SMILES\n")
            for smi in smiles_list:
                f.write(f"- {smi}\n")
""",

    # 示例文献数据
    'AIDD_Platform/example_papers/sample_paper.txt': 'Title: 示例BNCT文献\nAbstract: 这是一个用于平台测试的示例文献，包含BNCT靶点信息。',

    # 小白操作手册
    'AIDD_Platform/manual/README.txt': '小白操作指南:\n\n1. 安装 Python 3.10 或更高版本\n2. 安装依赖: pip install -r requirements.txt\n3. 配置 Zotero 和 OpenAI API Key\n4. 解压 ZIP 文件并运行 app.py: python app.py\n5. 打开浏览器访问 http://localhost:5000\n6. 输入要处理的文献数量并点击运行全流程\n7. 查看 obsidian_vault 文件夹内生成的笔记\n8. 可选: 使用 Git 或 Obsidian Sync 与团队共享笔记\n'}

for path, content in files_content.items():
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)

# 打包ZIP
zip_name = 'AIDD_Platform_with_examples_and_manual.zip'
with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zipf:
    for folder, _, files in os.walk('AIDD_Platform'):
        for file in files:
            full_path = os.path.join(folder, file)
            arcname = os.path.relpath(full_path, 'AIDD_Platform')
            zipf.write(full_path, arcname=os.path.join('AIDD_Platform', arcname))

print(f'✅ 可下载完整 ZIP 文件已生成: {zip_name}')
