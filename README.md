# AIDD 硼药筛选项目

面向硼药候选分子的 AI 驱动筛选（AIDD）项目初始化脚手架，包含数据、建模、对接、硼分析、筛选流程、可视化、实验记录与文档报告全链路目录。

## 当前目录结构（00-08 + 模块化 src）

```text
AIDD-Boron-Drug-Screening/
├─ 00_Data/
│  ├─ raw/
│  ├─ interim/
│  ├─ processed/
│  └─ external/
├─ 01_AI_Models/
│  ├─ training/
│  ├─ inference/
│  ├─ checkpoints/
│  └─ experiments/
├─ 02_Docking/
│  ├─ input/
│  ├─ scripts/
│  ├─ results/
│  └─ validation/
├─ 03_Boron_Analysis/
│  ├─ descriptors/
│  ├─ qsar/
│  ├─ reports/
│  ├─ stability/
│  ├─ toxicity/
│  └─ pharmacokinetics/
├─ 04_Screening_Pipeline/
│  ├─ stages/
│  ├─ configs/
│  └─ run_pipeline.py          # 兼容入口，转发到 scripts/run_pipeline.py
├─ 05_Visualization/
│  ├─ dashboards/
│  ├─ figures/
│  ├─ notebooks/
│  └─ templates/
├─ 06_Experiment_Records/
│  ├─ protocols/
│  ├─ results/
│  ├─ logs/
│  └─ samples/
├─ 07_Docs/
│  ├─ specs/
│  ├─ references/
│  ├─ methods/
│  └─ meeting_notes/
├─ 08_Reports/
│  ├─ weekly/
│  ├─ milestones/
│  ├─ final/
│  └─ publications/
├─ scripts/
│  └─ run_pipeline.py          # 统一流水线入口
├─ src/
│  ├─ chemistry/
│  │  └─ standardization.py
│  ├─ data/
│  │  └─ readers.py
│  ├─ curation/
│  │  ├─ filtering.py
│  │  └─ boron_analysis.py
│  ├─ docking/
│  │  └─ batch.py
│  ├─ modeling/
│  │  └─ gnn.py
│  ├─ pipeline/
│  │  ├─ preprocess.py
│  │  └─ runner.py
│  ├─ utils/
│  │  ├─ logging.py
│  │  └─ paths.py
│  ├─ data_prep.py             # 兼容模块
│  ├─ molecular_filter.py      # 兼容模块
│  ├─ gn_model.py              # 兼容模块
│  ├─ docking_batch.py         # 兼容模块
│  ├─ boron_analyzer.py        # 兼容模块
│  └─ run_pipeline.py          # 兼容入口
└─ tests/
   └─ test_entrypoints.py
```

## 2026AIDD 并入后的靶点筛选目录

`2026AIDD` 已并入主项目，靶点筛选阶段统一放在以下目录：

```text
00_Data/target_screening/
├─ raw/
│  ├─ tcga_expression/
│  ├─ tcga_clinical/
│  ├─ external_target_lists/
│  ├─ literature_exports/
│  └─ metadata/
├─ processed/
│  ├─ cleaned_expression/
│  ├─ cleaned_clinical/
│  ├─ merged_tables/
│  ├─ filtered_targets/
│  └─ qc_reports/
├─ final_candidates/
│  ├─ tables/
│  ├─ summaries/
│  └─ exports_for_validation/
└─ archive/
   ├─ old_versions/
   └─ deprecated_inputs/
```

配套流程目录：

```text
04_Screening_Pipeline/target_screening/{scripts,notebooks,configs,logs}
05_Visualization/target_screening/boxplots/{EGFR,FOLR1,SLC7A5}
06_Experiment_Records/target_screening/{screening_notes,decisions,run_records}
07_Docs/target_screening/{literature_notes,target_rationale,validation_notes}
09_PPT/target_screening
99_Archive/{unsorted_from_2026AIDD,legacy_outputs,migration_logs}
```

靶点筛选数据流固定为：`raw -> processed -> final_candidates`。

## 本次重构摘要

- `src` 从扁平脚本重构为职责清晰的包结构：`chemistry/data/curation/docking/modeling/pipeline/utils`
- 真正的流水线实现统一到 `scripts/run_pipeline.py -> src.pipeline.runner`
- 原有 `src/run_pipeline.py` 与 `04_Screening_Pipeline/run_pipeline.py` 保留为兼容转发入口
- 原有扁平模块保留为兼容包装层，避免现有用户导入路径立即失效
- 当前对 `boron_analysis` 和部分 docking 环境发现逻辑仅做迁移，未做语义重写；相关职责边界已用 `TODO` 标记

## 筛选与 BNCT 标准

- 靶点：`20S_Proteasome`
- AI 评分阈值：`AI > 0.7`
- 分子对接阈值：`Docking < -8.0`
- 硼含量阈值：`Boron > 5%`
- BNCT 标准说明：**肿瘤硼浓度 >= 30 ug/g**

## 安装

### pip

```bash
pip install -r requirements.txt
```

### conda-forge（推荐用于科研环境）

```bash
conda create -n aidd-boron python=3.10 -y
conda activate aidd-boron
conda install -c conda-forge rdkit openmm deepchem scikit-learn pandas matplotlib seaborn jupyter openpyxl pyyaml numpy -y
pip install torch torch-geometric
```

## How to Run

### 1. 运行完整流水线

```bash
python scripts/run_pipeline.py \
  --input 00_Data/raw/library.sdf \
  --output 08_Reports/pipeline_runs/run_001 \
  --config config.yaml \
  --step all
```

该命令按顺序执行：`preprocess -> filter -> train -> dock -> analyze`。

### 2. 单步执行

```bash
python scripts/run_pipeline.py --input 00_Data/raw/library.sdf --output 08_Reports/pipeline_runs/run_001 --step preprocess --config config.yaml
python scripts/run_pipeline.py --output 08_Reports/pipeline_runs/run_001 --step filter --config config.yaml
python scripts/run_pipeline.py --output 08_Reports/pipeline_runs/run_001 --step train --config config.yaml
python scripts/run_pipeline.py --output 08_Reports/pipeline_runs/run_001 --step dock --config config.yaml
python scripts/run_pipeline.py --output 08_Reports/pipeline_runs/run_001 --step analyze --config config.yaml
```

说明：
- `preprocess` 读取 `--input` 中的 `SDF/CSV` 并生成 `preprocessed_dataset.csv`
- `filter` 基于 `preprocessed_dataset.csv` 生成 `cleaned_dataset.csv`
- `train` 使用 `cleaned_dataset.csv` 和 `config.yaml` 中的 `training.target_column`
- `dock` 需要 `config.yaml` 中的 `docking.receptor` 与 `docking.ligand_dir`，默认指向 `02_Docking/input/`
- `analyze` 基于 `cleaned_dataset.csv` 生成 `boron_safety_report.json`

### 3. 断点续跑

```bash
python scripts/run_pipeline.py \
  --input 00_Data/raw/library.sdf \
  --output 08_Reports/pipeline_runs/run_001 \
  --config config.yaml \
  --step all \
  --resume
```

运行状态保存在 `logs/pipeline_state.json`，日志文件保存在 `logs/pipeline_YYYYMMDD.log`。

### 4. 兼容入口

以下旧入口仍可运行，但仅作为兼容层保留：

```bash
python src/run_pipeline.py --help
python 04_Screening_Pipeline/run_pipeline.py --help
```

### 5. 依赖检测

- `train` 步骤会检查 `torch-geometric` 是否可用
- `dock` 步骤会优先检查 `gnina`，若未安装且检测到 `vina`，会自动回退到 `vina`
- 若二者都不存在，流水线会直接失败并给出安装提示

## 快速开始

1. 准备输入数据到 `00_Data/raw/`。
2. 靶点筛选数据放到 `00_Data/target_screening/raw/`，并将中间结果写入 `processed/`，最终候选写入 `final_candidates/`。
3. 按 `config.yaml` 调整阈值、训练参数和对接参数。
4. 用 `scripts/run_pipeline.py` 串联执行筛选流程并将结果输出到 `08_Reports/`。

## Zotero BNCT 文献抽取

新增的 Zotero 文献整理流程用于把 BNCT 相关文献从 Zotero 子笔记转换成项目可训练的结构化 CSV。

模板文件：

- `07_Docs/templates/zotero_bnct_note_template.js`

使用方式：

1. 在 Zotero 中用模板为文献条目生成子笔记。
2. 模板会在笔记中写入人类可读摘要，以及带以下边界的机器块：
   - `AIDD_STRUCTURED_JSON_START`
   - `AIDD_STRUCTURED_JSON_END`
3. 从 Zotero 导出包含这些子笔记的 `Zotero JSON`。
4. 运行批处理脚本：

```bash
python scripts/export_zotero_bnct_csv.py \
  --input-zotero-json path/to/zotero_export.json \
  --output-dir . \
  --run-standardization \
  --schema-version 1.0
```

输出目录：

- 原始导出拷贝：`00_Data/raw/literature_curations/`
- 中间表：
  - `00_Data/interim/literature_curations/bnct_papers_TIMESTAMP.csv`
  - `00_Data/interim/literature_curations/bnct_compound_records_TIMESTAMP.csv`
  - `00_Data/interim/literature_curations/bnct_synthesis_records_TIMESTAMP.csv`
- 训练表：
  - `00_Data/processed/literature_curations/bnct_training_compounds_TIMESTAMP.csv`
- 审计表：
  - `audit/zotero_bnct_extraction_audit_TIMESTAMP.csv`

说明：

- 训练表兼容项目当前 `CSV -> SMILES -> descriptor` 风格，保留 `compound_id`、`smiles_raw`、`smiles_std` 等关键列。
- 含硼 SMILES 会复用现有 `RDKit` 标准化逻辑。
- 非法 JSON、缺失机器块、非法 SMILES 不会静默丢弃，都会进入 audit CSV。

## Boron-Aware GNINA Workflow

该 workflow 用于让含硼配体直接进入 `gnina` 对接流程，并在结果汇总时优先采用 CNN 相关分数。

配置文件：
- `02_Docking/configs/gnina_boron.yaml`

关键原则：
- 含硼配体不会被默认排除
- 默认使用 `--cnn_scoring rescore`
- 保留经验打分 `minimizedAffinity` 作为参考项
- 最终排序优先使用 `cnn_score`，其次 `cnn_affinity`，最后才回退到经验打分
- 输出 `warning` 字段，用于标记 `boron_ligand` 和 `possible_ood_risk`
- 可与 `src/curation/boron_analysis.py` 生成的 boron analysis JSON 合并

### 1. 运行 gnina 批处理

```bash
python 02_Docking/scripts/run_gnina_batch.py --config 02_Docking/configs/gnina_boron.yaml
```

该步骤会：
- 读取 `02_Docking/input/ligands/`
- 将 gnina 输出写到 `02_Docking/results/sdf/`
- 将运行日志写到 `02_Docking/results/logs/`
- 生成批处理清单 `02_Docking/results/csv/gnina_batch_manifest.csv`

### 2. 解析 gnina SDF 输出

```bash
python 02_Docking/scripts/parse_gnina_sdf.py --config 02_Docking/configs/gnina_boron.yaml
```

该步骤会生成：
- `02_Docking/results/csv/docking_results.csv`

主要字段包括：
- `cnn_score`
- `cnn_affinity`
- `minimized_affinity`
- `warning`
- `ranking_basis`

### 3. 合并 boron analysis 报告

先确保已经有 boron analysis JSON，例如：
- `03_Boron_Analysis/reports/boron_safety_report.json`

然后执行：

```bash
python 02_Docking/scripts/merge_gnina_boron_report.py --config 02_Docking/configs/gnina_boron.yaml
```

该步骤会生成：
- `02_Docking/results/csv/final_ranked_candidates.csv`

### 4. 测试

```bash
python -m pytest -q tests/test_gnina_runner.py tests/test_gnina_parser.py
```

若当前环境没有 `gnina` 二进制，runner 层的实际可执行检查会自动跳过，不会导致整套 `pytest` 失败。
