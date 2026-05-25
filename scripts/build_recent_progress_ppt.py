"""Build the recent progress report deck for the AIDD boron project.

Purpose:
    Convert the weekly Markdown report into a concise PowerPoint deck for a
    supervisor-facing progress update.
Inputs:
    Repository-local project status and manually curated slide text.
Outputs:
    Editable PPTX and PNG preview images under ``09_PPT/target_screening``.
Key assumptions:
    The deck is a live progress report, so each slide carries one primary
    message and avoids dense report-style paragraphs.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_AUTO_SIZE
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "09_PPT" / "target_screening"
PREVIEW_DIR = OUT_DIR / "recent_progress_20260430_previews"
PPTX_PATH = OUT_DIR / "AIDD含硼药物筛选项目_近期工作成果汇报_20260430.pptx"

SLIDE_W = 13.333
SLIDE_H = 7.5


class C:
    """Deck color tokens."""

    INK = "10202A"
    INK_2 = "1F3A44"
    GREEN = "00A676"
    GREEN_DARK = "007C64"
    AMBER = "F6C85F"
    CREAM = "F7F3E8"
    MIST = "E6F1EC"
    WHITE = "FFFFFF"
    MUTED = "668087"
    RED = "C84630"
    BLUE = "2E6F95"


FONT = "Microsoft YaHei"


@dataclass(frozen=True)
class DeckSlide:
    title: str
    subtitle: str
    bullets: tuple[str, ...]
    kind: str = "bullets"
    kicker: str = ""


SLIDES: tuple[DeckSlide, ...] = (
    DeckSlide(
        title="AIDD 含硼药物筛选项目",
        subtitle="近期工作成果汇报：从 0 搭建可复现、可追踪的 BNCT 候选分子筛选框架",
        bullets=(
            "汇报日期：2026-04-30",
            "核心定位：先建立研究级基础设施，再进入候选分子结论",
            "项目仓库：AIDD-Boron-Drug-Screening",
        ),
        kind="cover",
        kicker="BNCT | Boron-aware AIDD pipeline",
    ),
    DeckSlide(
        title="本阶段主线：先把筛选体系搭起来",
        subtitle="当前工作重点不是过早给出候选药物，而是建立后续结果可信的工程底座。",
        bullets=(
            "统一目录：数据、模型、对接、分析、报告分层管理",
            "统一入口：scripts/run_pipeline.py 作为权威 pipeline CLI",
            "统一配置：config.yaml 管理阈值、路径、训练和 docking 参数",
            "统一证据链：每条数据保留来源、转换、失败原因和审计记录",
        ),
        kind="thesis",
        kicker="01 / 项目定位",
    ),
    DeckSlide(
        title="从空项目到研究型仓库结构",
        subtitle="项目已经从散乱脚本整理为覆盖 AIDD 全流程的模块化仓库。",
        bullets=(
            "00_Data：raw / interim / processed / external",
            "01_AI_Models：training / inference / checkpoints / experiments",
            "02_Docking：input / scripts / results / validation",
            "03_Boron_Analysis：descriptors / qsar / reports / safety modules",
            "04-09：pipeline、visualization、records、docs、reports、PPT",
            "src + scripts + tests：核心代码、执行入口和自动化验证",
        ),
        kind="architecture",
        kicker="02 / 工程结构",
    ),
    DeckSlide(
        title="统一 pipeline 已经成型",
        subtitle="后续实验优先通过统一入口执行，避免绕过流程直接调用内部模块。",
        bullets=(
            "权威入口：python scripts/run_pipeline.py",
            "固定步骤：preprocess -> filter -> train -> dock -> analyze",
            "依赖关系：filter 依赖 preprocess；train 依赖 cleaned_dataset.csv",
            "docking 依赖 receptor 和 ligand_dir；analyze 依赖处理后数据",
            "状态文件：logs/pipeline_state.json，禁止随意删除或覆盖",
        ),
        kind="pipeline",
        kicker="03 / 流程入口",
    ),
    DeckSlide(
        title="配置与筛选标准已集中管理",
        subtitle="关键参数已经从代码中抽离到 config.yaml，便于复现实验和老师审核。",
        bullets=(
            "主筛选靶点：20S_Proteasome",
            "AI 评分阈值：AI > 0.7",
            "对接阈值：Docking < -8.0",
            "硼含量阈值：Boron > 5%",
            "BNCT 参考标准：肿瘤硼浓度 >= 30 ug/g",
            "已核对：training.target_column、docking.receptor、docking.ligand_dir 均存在",
        ),
        kind="config",
        kicker="04 / 参数标准",
    ),
    DeckSlide(
        title="数据资产已开始沉淀",
        subtitle="项目已纳入公共数据库、TCGA 靶点筛选数据和小批量 docking 输入。",
        bullets=(
            "DrugBank 原始 XML：00_Data/raw/drugbank/full_database.xml",
            "TCGA BRCA 临床数据：target_screening/raw/tcga_clinical",
            "TCGA 表达矩阵：target_screening/raw/tcga_expression",
            "TNBC 靶点验证合并表：processed/merged_tables",
            "docking 输入：3W32.pdb 受体 + 8 个 .pdbqt 含硼相关配体",
        ),
        kind="data",
        kicker="05 / 数据基础",
    ),
    DeckSlide(
        title="含硼分子与文献整理被纳入可审计流程",
        subtitle="重点是不静默丢弃失败记录，并保留原始结构和标准化结果。",
        bullets=(
            "含硼分子字段：SMILES、InChI、InChIKey、boron_count、boron_fraction_wt",
            "标准化失败时保留原始结构和失败原因",
            "Zotero 模板支持人工摘要 + 机器可解析 JSON 块",
            "导出结果分为论文表、化合物表、合成表、训练表和 audit 表",
            "非法 JSON、缺失机器块、非法 SMILES 均进入审计表",
        ),
        kind="curation",
        kicker="06 / 数据治理",
    ),
    DeckSlide(
        title="GNINA 优先的含硼 docking workflow 已搭建",
        subtitle="对接分数只作为筛选证据之一，不能替代化学合理性和实验验证。",
        bullets=(
            "后端优先级：GNINA -> AutoDock Vina -> 明确失败",
            "不把硼原子强行转换成其他 atom type",
            "排序依据：cnn_score -> cnn_affinity -> minimizedAffinity",
            "结果标记：boron_ligand 与 possible_ood_risk",
            "下一步只做小批量测试，不直接进入大规模 docking",
        ),
        kind="docking",
        kicker="07 / 对接流程",
    ),
    DeckSlide(
        title="自动化验证已开始，但仍有两个工程问题",
        subtitle="当前状态说明项目已经可测，同时也暴露出下一步必须修复的环境问题。",
        bullets=(
            "pytest 当前结果：22 passed, 2 skipped, 1 failed",
            "失败点：src/run_pipeline.py 在 Windows 中表现为异常 reparse point",
            "bash 脚本当前无法启动：Bash/0x80070422",
            "主入口 scripts/run_pipeline.py 和 04_Screening_Pipeline/run_pipeline.py 可读取",
            "结论：框架成立，但需先修复兼容入口和 WSL/bash 环境",
        ),
        kind="qa",
        kicker="08 / 验证状态",
    ),
    DeckSlide(
        title="当前边界：还不能宣称已得到可靠候选药物",
        subtitle="本阶段成果是基础设施和证据链，不是最终筛选结论。",
        bullets=(
            "需要继续补齐 PubChem / ChEMBL 含硼分子检索与去重",
            "需要解析 DrugBank 中含硼药物记录并生成统一 compound table",
            "需要确认 activity_value 是否适合作为训练目标",
            "需要完成小批量 docking 验证和失败原因记录",
            "需要进行候选分子人工复核，区分观察事实与推断标签",
        ),
        kind="risk",
        kicker="09 / 风险说明",
    ),
    DeckSlide(
        title="下一步计划：先跑通，再扩展，再给候选",
        subtitle="按工程可运行、数据可追踪、结果可解释的顺序推进。",
        bullets=(
            "1. 修复工程入口和 WSL/bash 环境，确保 pytest 和环境检查通过",
            "2. 构建第一版含硼分子标准化数据集和 audit 表",
            "3. 完善 Zotero BNCT 文献人工整理流程",
            "4. 使用 3W32.pdb 和 8 个配体进行小批量 GNINA/Vina 验证",
            "5. 建立 baseline QSAR/排序模型，优先使用保守可解释方法",
            "6. 生成候选分子初筛报告和下一版 PPT 汇报材料",
        ),
        kind="roadmap",
        kicker="10 / 工作计划",
    ),
    DeckSlide(
        title="需要老师确认的方向",
        subtitle="下一阶段进入数据和模型验证前，建议先确认以下关键选择。",
        bullets=(
            "是否继续以 20S_Proteasome 作为当前主筛选靶点",
            "是否优先围绕 TNBC/BNCT 相关转运体和受体扩展靶点列表",
            "DrugBank、PubChem、ChEMBL、文献数据的优先级如何排序",
            "小批量 docking 验证是否采用现有 3W32.pdb 和 8 个配体作为第一批",
            "baseline 模型优先做 QSAR 回归，还是先做解释型候选排序",
        ),
        kind="ask",
        kicker="11 / 讨论点",
    ),
)


def rgb(hex_color: str) -> RGBColor:
    """Convert a hex color token into a PowerPoint RGBColor."""

    value = hex_color.lstrip("#")
    return RGBColor(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def add_textbox(
    slide,
    text_value: str,
    left: float,
    top: float,
    width: float,
    height: float,
    font_size: int,
    color: str = C.INK,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    line_spacing: float = 1.05,
):
    """Add a consistently formatted text box."""

    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    p = frame.paragraphs[0]
    p.text = text_value
    p.alignment = align
    p.line_spacing = line_spacing
    run = p.runs[0]
    run.font.name = FONT
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    return box


def add_bullet_list(
    slide,
    bullets: Iterable[str],
    left: float,
    top: float,
    width: float,
    height: float,
    font_size: int = 18,
    color: str = C.INK,
    gap_size: int = 7,
) -> None:
    """Add a readable bullet list with manual bullets for predictable layout."""

    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    for idx, bullet in enumerate(bullets):
        p = frame.paragraphs[0] if idx == 0 else frame.add_paragraph()
        p.text = f"· {bullet}"
        p.font.name = FONT
        p.font.size = Pt(font_size)
        p.font.color.rgb = rgb(color)
        p.space_after = Pt(gap_size)
        p.line_spacing = 1.04


def add_footer(slide, index: int) -> None:
    """Add a quiet footer with project context and slide number."""

    add_textbox(
        slide,
        "AIDD Boron Drug Screening | 近期工作成果汇报",
        0.55,
        7.05,
        7.2,
        0.25,
        8,
        color=C.MUTED,
    )
    add_textbox(
        slide,
        f"{index:02d}",
        12.35,
        7.03,
        0.45,
        0.25,
        9,
        color=C.MUTED,
        align=PP_ALIGN.RIGHT,
    )


def add_common_background(slide, index: int) -> None:
    """Create the reusable calm scientific background."""

    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(SLIDE_W), Inches(SLIDE_H))
    bg.fill.solid()
    bg.fill.fore_color.rgb = rgb(C.CREAM)
    bg.line.fill.background()

    band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.28), Inches(SLIDE_H))
    band.fill.solid()
    band.fill.fore_color.rgb = rgb(C.GREEN)
    band.line.fill.background()

    accent = slide.shapes.add_shape(
        MSO_SHAPE.PARALLELOGRAM,
        Inches(10.85),
        Inches(-0.4),
        Inches(3.25),
        Inches(1.05),
    )
    accent.fill.solid()
    accent.fill.fore_color.rgb = rgb(C.AMBER if index % 3 == 0 else C.MIST)
    accent.line.fill.background()


def add_title_block(slide, spec: DeckSlide) -> None:
    """Add the shared slide title system."""

    add_textbox(slide, spec.kicker, 0.62, 0.36, 5.6, 0.28, 9, color=C.GREEN_DARK, bold=True)
    add_textbox(slide, spec.title, 0.62, 0.72, 8.7, 0.72, 26, color=C.INK, bold=True)
    add_textbox(slide, spec.subtitle, 0.64, 1.43, 10.2, 0.45, 12, color=C.MUTED)


def add_node(slide, x: float, y: float, label: str, color: str = C.GREEN, size: float = 0.55) -> None:
    """Add one molecule-like node with a label."""

    circ = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(size), Inches(size))
    circ.fill.solid()
    circ.fill.fore_color.rgb = rgb(color)
    circ.line.color.rgb = rgb(C.WHITE)
    circ.line.width = Pt(1.1)
    add_textbox(slide, label, x - 0.18, y + size + 0.05, size + 0.36, 0.24, 7, color=C.INK, align=PP_ALIGN.CENTER)


def add_line(slide, x1: float, y1: float, x2: float, y2: float, color: str = C.GREEN_DARK, width: float = 1.7) -> None:
    """Add a connector line."""

    line = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        Inches(x1),
        Inches(y1),
        Inches(x2),
        Inches(y2),
    )
    line.line.color.rgb = rgb(color)
    line.line.width = Pt(width)


def make_cover(slide, spec: DeckSlide) -> None:
    """Build a type-led scientific cover slide."""

    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(SLIDE_W), Inches(SLIDE_H))
    bg.fill.solid()
    bg.fill.fore_color.rgb = rgb(C.INK)
    bg.line.fill.background()

    field = slide.shapes.add_shape(MSO_SHAPE.PARALLELOGRAM, Inches(7.1), Inches(-0.3), Inches(7.1), Inches(8.4))
    field.fill.solid()
    field.fill.fore_color.rgb = rgb(C.GREEN_DARK)
    field.line.fill.background()

    add_line(slide, 8.1, 2.0, 9.2, 1.45, C.MIST, 2.0)
    add_line(slide, 9.2, 1.45, 10.4, 2.2, C.MIST, 2.0)
    add_line(slide, 9.2, 1.45, 9.45, 3.0, C.MIST, 2.0)
    add_line(slide, 10.4, 2.2, 11.45, 1.65, C.MIST, 2.0)
    add_line(slide, 9.45, 3.0, 10.55, 3.7, C.MIST, 2.0)
    add_node(slide, 7.8, 1.72, "B", C.AMBER, 0.72)
    add_node(slide, 8.88, 1.17, "N", C.MIST, 0.62)
    add_node(slide, 10.12, 1.95, "C", C.MIST, 0.58)
    add_node(slide, 9.18, 2.75, "B", C.AMBER, 0.72)
    add_node(slide, 11.18, 1.38, "O", C.MIST, 0.55)
    add_node(slide, 10.3, 3.46, "B", C.AMBER, 0.68)

    add_textbox(slide, spec.kicker, 0.72, 0.62, 5.6, 0.32, 10, color=C.AMBER, bold=True)
    add_textbox(slide, "AIDD 含硼药物\n筛选项目", 0.68, 1.38, 6.6, 1.8, 34, color=C.WHITE, bold=True)
    add_textbox(slide, spec.subtitle, 0.72, 3.52, 5.9, 0.86, 15, color=C.MIST)
    add_bullet_list(slide, spec.bullets, 0.72, 4.78, 5.65, 1.05, 12, color=C.WHITE, gap_size=3)
    add_textbox(slide, "从工程底座到可复现证据链", 0.72, 6.52, 5.2, 0.34, 12, color=C.AMBER, bold=True)


def make_thesis(slide, spec: DeckSlide) -> None:
    """Build the main thesis slide."""

    add_common_background(slide, 2)
    add_title_block(slide, spec)
    add_textbox(slide, "从 0 到 1", 0.72, 2.45, 3.4, 0.8, 34, color=C.GREEN_DARK, bold=True)
    add_textbox(slide, "不是一次性分析，而是把后续结论变成可复查的流程。", 0.76, 3.22, 4.05, 0.55, 15, color=C.INK)
    labels = ("目录", "入口", "配置", "审计")
    for i, label in enumerate(labels):
        x = 5.25 + i * 1.8
        y = 2.58 + (0.35 if i % 2 else 0)
        add_node(slide, x, y, label, C.AMBER if i % 2 else C.GREEN, 0.72)
        if i:
            add_line(slide, x - 1.05, y + 0.35, x, y + 0.35, C.GREEN_DARK, 2)
    add_bullet_list(slide, spec.bullets, 0.78, 4.35, 11.4, 1.85, 17, color=C.INK)
    add_footer(slide, 2)


def make_architecture(slide, spec: DeckSlide) -> None:
    """Build a directory architecture slide."""

    add_common_background(slide, 3)
    add_title_block(slide, spec)
    lanes = [
        ("数据层", "00_Data\nraw / interim / processed"),
        ("计算层", "01_AI_Models\n02_Docking\n03_Boron_Analysis"),
        ("流程层", "04_Screening_Pipeline\nscripts / src"),
        ("输出层", "05_Visualization\n08_Reports\n09_PPT"),
    ]
    for i, (head, body) in enumerate(lanes):
        x = 0.75 + i * 3.05
        rect = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(2.25), Inches(2.65), Inches(2.3))
        rect.fill.solid()
        rect.fill.fore_color.rgb = rgb(C.WHITE)
        rect.line.color.rgb = rgb(C.MIST)
        add_textbox(slide, head, x + 0.18, 2.48, 2.2, 0.36, 17, color=C.GREEN_DARK, bold=True, align=PP_ALIGN.CENTER)
        add_textbox(slide, body, x + 0.18, 3.04, 2.25, 0.85, 13, color=C.INK, align=PP_ALIGN.CENTER)
        if i < 3:
            add_line(slide, x + 2.72, 3.4, x + 3.02, 3.4, C.GREEN_DARK, 2.6)
    add_bullet_list(slide, ("意义：把数据 - 处理 - 筛选 - 对接 - 建模 - 报告拆成清晰模块", "避免路径散乱、手工步骤不可追踪、结果无法复现"), 1.0, 5.25, 10.8, 0.85, 16)
    add_footer(slide, 3)


def make_pipeline(slide, spec: DeckSlide) -> None:
    """Build a pipeline slide."""

    add_common_background(slide, 4)
    add_title_block(slide, spec)
    steps = ["preprocess", "filter", "train", "dock", "analyze"]
    for i, step in enumerate(steps):
        x = 0.9 + i * 2.35
        shape = slide.shapes.add_shape(MSO_SHAPE.CHEVRON, Inches(x), Inches(2.35), Inches(2.0), Inches(1.0))
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb(C.GREEN_DARK if i < 2 else C.INK_2)
        shape.line.fill.background()
        add_textbox(slide, step, x + 0.12, 2.64, 1.55, 0.32, 13, color=C.WHITE, bold=True, align=PP_ALIGN.CENTER)
    add_textbox(slide, "权威入口", 0.95, 3.98, 1.4, 0.34, 12, color=C.GREEN_DARK, bold=True)
    add_textbox(slide, "python scripts/run_pipeline.py", 2.1, 3.96, 4.0, 0.34, 14, color=C.INK, bold=True)
    add_bullet_list(slide, spec.bullets[2:], 0.95, 4.75, 10.6, 1.25, 15, color=C.INK, gap_size=4)
    add_footer(slide, 4)


def make_config(slide, spec: DeckSlide) -> None:
    """Build a threshold/config slide."""

    add_common_background(slide, 5)
    add_title_block(slide, spec)
    metrics = [
        ("靶点", "20S\nProteasome", C.GREEN_DARK),
        ("AI", "> 0.7", C.BLUE),
        ("Docking", "< -8.0", C.INK_2),
        ("Boron", "> 5%", C.AMBER),
        ("BNCT", ">= 30 ug/g", C.GREEN),
    ]
    for i, (label, value, color) in enumerate(metrics):
        x = 0.72 + i * 2.48
        add_textbox(slide, label, x, 2.25, 2.05, 0.28, 11, color=C.MUTED, bold=True, align=PP_ALIGN.CENTER)
        add_textbox(slide, value, x, 2.66, 2.08, 0.72, 24, color=color, bold=True, align=PP_ALIGN.CENTER)
    add_bullet_list(slide, spec.bullets[5:], 0.95, 4.32, 11.0, 0.58, 16, color=C.INK)
    add_textbox(slide, "配置集中化的价值：阈值调整可被审查，运行结果可按同一版本复现。", 0.96, 5.35, 10.6, 0.48, 18, color=C.INK, bold=True)
    add_footer(slide, 5)


def make_data(slide, spec: DeckSlide) -> None:
    """Build a data assets slide."""

    add_common_background(slide, 6)
    add_title_block(slide, spec)
    left_items = spec.bullets[:4]
    right_items = ("受体：3W32.pdb", "配体：8 个 .pdbqt", "靶点筛选流：raw -> processed -> final_candidates")
    add_bullet_list(slide, left_items, 0.82, 2.28, 6.0, 2.4, 16)
    rect = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.25), Inches(2.15), Inches(4.9), Inches(2.55))
    rect.fill.solid()
    rect.fill.fore_color.rgb = rgb(C.INK_2)
    rect.line.fill.background()
    add_textbox(slide, "Docking 输入已具备", 7.62, 2.45, 3.8, 0.38, 19, color=C.WHITE, bold=True)
    add_bullet_list(slide, right_items, 7.62, 3.05, 3.95, 1.05, 14, color=C.MIST, gap_size=3)
    add_textbox(slide, "数据资产从“文件堆积”转向“按阶段归档”。", 0.92, 5.45, 10.4, 0.44, 18, color=C.GREEN_DARK, bold=True)
    add_footer(slide, 6)


def make_curation(slide, spec: DeckSlide) -> None:
    """Build a curation/audit slide."""

    add_common_background(slide, 7)
    add_title_block(slide, spec)
    flow = [("Zotero\n笔记"), ("JSON\n机器块"), ("CSV\n训练表"), ("audit\n审计表")]
    for i, label in enumerate(flow):
        x = 1.0 + i * 2.85
        circ = slide.shapes.add_shape(MSO_SHAPE.HEXAGON, Inches(x), Inches(2.35), Inches(1.55), Inches(1.08))
        circ.fill.solid()
        circ.fill.fore_color.rgb = rgb(C.GREEN_DARK if i < 3 else C.AMBER)
        circ.line.fill.background()
        add_textbox(slide, label, x + 0.13, 2.58, 1.25, 0.48, 14, color=C.WHITE if i < 3 else C.INK, bold=True, align=PP_ALIGN.CENTER)
        if i < 3:
            add_line(slide, x + 1.62, 2.9, x + 2.45, 2.9, C.GREEN_DARK, 2.0)
    add_bullet_list(slide, spec.bullets[:3], 0.9, 4.12, 5.5, 1.2, 15)
    add_bullet_list(slide, spec.bullets[3:], 6.75, 4.12, 5.35, 1.2, 15)
    add_footer(slide, 7)


def make_docking(slide, spec: DeckSlide) -> None:
    """Build the GNINA workflow slide."""

    add_common_background(slide, 8)
    add_title_block(slide, spec)
    steps = [("GNINA", "primary"), ("Vina", "fallback"), ("Fail", "explicit")]
    for i, (name, sub) in enumerate(steps):
        x = 1.05 + i * 3.45
        color = [C.GREEN_DARK, C.BLUE, C.RED][i]
        add_textbox(slide, name, x, 2.18, 2.6, 0.58, 25, color=color, bold=True, align=PP_ALIGN.CENTER)
        add_textbox(slide, sub, x, 2.78, 2.6, 0.26, 10, color=C.MUTED, bold=True, align=PP_ALIGN.CENTER)
        if i < 2:
            add_line(slide, x + 2.35, 2.55, x + 3.0, 2.55, C.GREEN_DARK, 2.5)
    add_textbox(slide, "排序依据", 0.95, 4.05, 1.4, 0.34, 13, color=C.GREEN_DARK, bold=True)
    add_textbox(slide, "cnn_score -> cnn_affinity -> minimizedAffinity", 2.25, 4.03, 6.4, 0.34, 18, color=C.INK, bold=True)
    add_bullet_list(slide, spec.bullets[1:], 0.95, 4.82, 10.9, 1.25, 15)
    add_footer(slide, 8)


def make_qa(slide, spec: DeckSlide) -> None:
    """Build a validation status slide."""

    add_common_background(slide, 9)
    add_title_block(slide, spec)
    add_textbox(slide, "22", 0.95, 2.25, 1.4, 0.72, 40, color=C.GREEN_DARK, bold=True, align=PP_ALIGN.CENTER)
    add_textbox(slide, "passed", 0.95, 2.95, 1.4, 0.25, 10, color=C.MUTED, align=PP_ALIGN.CENTER)
    add_textbox(slide, "2", 2.65, 2.25, 1.0, 0.72, 40, color=C.AMBER, bold=True, align=PP_ALIGN.CENTER)
    add_textbox(slide, "skipped", 2.65, 2.95, 1.0, 0.25, 10, color=C.MUTED, align=PP_ALIGN.CENTER)
    add_textbox(slide, "1", 3.95, 2.25, 1.0, 0.72, 40, color=C.RED, bold=True, align=PP_ALIGN.CENTER)
    add_textbox(slide, "failed", 3.95, 2.95, 1.0, 0.25, 10, color=C.MUTED, align=PP_ALIGN.CENTER)
    add_bullet_list(slide, spec.bullets[1:], 5.65, 2.2, 6.1, 2.1, 15)
    add_textbox(slide, "判断：框架成立，但进入大规模实验前必须先修复入口和环境。", 0.95, 5.38, 10.5, 0.42, 17, color=C.INK, bold=True)
    add_footer(slide, 9)


def make_risk(slide, spec: DeckSlide) -> None:
    """Build a risk/boundary slide."""

    add_common_background(slide, 10)
    add_title_block(slide, spec)
    add_textbox(slide, "不把基础设施成果包装成候选药物结论", 0.95, 2.25, 7.8, 0.58, 25, color=C.RED, bold=True)
    add_bullet_list(slide, spec.bullets, 1.0, 3.25, 10.9, 2.15, 16)
    add_footer(slide, 10)


def make_roadmap(slide, spec: DeckSlide) -> None:
    """Build a six-step roadmap slide."""

    add_common_background(slide, 11)
    add_title_block(slide, spec)
    items = [b.split(". ", 1)[1] if ". " in b else b for b in spec.bullets]
    for i, item in enumerate(items):
        x = 0.75 + (i % 3) * 4.1
        y = 2.25 + (i // 3) * 1.55
        add_textbox(slide, f"{i + 1}", x, y, 0.5, 0.42, 19, color=C.GREEN_DARK, bold=True, align=PP_ALIGN.CENTER)
        add_textbox(slide, item, x + 0.62, y + 0.02, 3.1, 0.64, 13, color=C.INK, bold=True)
    add_textbox(slide, "推进原则：先跑通，再扩展，再给候选。", 0.95, 6.05, 8.0, 0.36, 18, color=C.GREEN_DARK, bold=True)
    add_footer(slide, 11)


def make_ask(slide, spec: DeckSlide) -> None:
    """Build the discussion slide."""

    add_common_background(slide, 12)
    add_title_block(slide, spec)
    add_bullet_list(slide, spec.bullets, 0.95, 2.3, 10.9, 2.35, 16)
    add_textbox(slide, "本次希望确认：靶点方向、数据优先级、第一批 docking 验证方案、baseline 建模目标。", 0.95, 5.55, 10.8, 0.5, 18, color=C.GREEN_DARK, bold=True)
    add_footer(slide, 12)


def build_pptx() -> None:
    """Create the editable PPTX deck."""

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank = prs.slide_layouts[6]

    makers = {
        "cover": make_cover,
        "thesis": make_thesis,
        "architecture": make_architecture,
        "pipeline": make_pipeline,
        "config": make_config,
        "data": make_data,
        "curation": make_curation,
        "docking": make_docking,
        "qa": make_qa,
        "risk": make_risk,
        "roadmap": make_roadmap,
        "ask": make_ask,
    }

    for spec in SLIDES:
        slide = prs.slides.add_slide(blank)
        makers[spec.kind](slide, spec)

    prs.save(PPTX_PATH)


def get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a Windows CJK-capable font for PNG previews."""

    candidates = [
        Path("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/simhei.ttf"),
        Path("C:/Windows/Fonts/simsun.ttc"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def wrap_text(draw: ImageDraw.ImageDraw, text_value: str, font, max_width: int) -> list[str]:
    """Wrap Chinese/English mixed text for preview PNGs."""

    lines: list[str] = []
    for para in text_value.split("\n"):
        current = ""
        for ch in para:
            test = current + ch
            if draw.textbbox((0, 0), test, font=font)[2] <= max_width:
                current = test
            else:
                if current:
                    lines.append(current)
                current = ch
        if current:
            lines.append(current)
    return lines


def draw_wrapped(draw, xy, text_value, font, fill, max_width, line_gap=6) -> int:
    """Draw wrapped text and return the final y position."""

    x, y = xy
    for line in wrap_text(draw, text_value, font, max_width):
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + line_gap
    return y


def build_previews() -> None:
    """Create PNG preview images that mirror the slide content and hierarchy."""

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    w, h = 1920, 1080
    scale_x = w / SLIDE_W
    scale_y = h / SLIDE_H

    for idx, spec in enumerate(SLIDES, start=1):
        img = Image.new("RGB", (w, h), f"#{C.INK if spec.kind == 'cover' else C.CREAM}")
        draw = ImageDraw.Draw(img)
        if spec.kind == "cover":
            draw.polygon([(1020, -50), (1920, -50), (1920, 1080), (1260, 1080)], fill=f"#{C.GREEN_DARK}")
            draw.text((100, 92), spec.kicker, font=get_font(30, True), fill=f"#{C.AMBER}")
            draw_wrapped(draw, (100, 215), "AIDD 含硼药物\n筛选项目", get_font(80, True), f"#{C.WHITE}", 780, 10)
            draw_wrapped(draw, (104, 540), spec.subtitle, get_font(36), f"#{C.MIST}", 760, 8)
            y = 720
            for bullet in spec.bullets:
                draw_wrapped(draw, (115, y), f"· {bullet}", get_font(27), f"#{C.WHITE}", 760, 6)
                y += 48
            for x, y0, t, col in [(1240, 260, "B", C.AMBER), (1390, 205, "N", C.MIST), (1540, 320, "C", C.MIST), (1400, 440, "B", C.AMBER)]:
                draw.ellipse((x, y0, x + 90, y0 + 90), fill=f"#{col}", outline=f"#{C.WHITE}", width=3)
                draw.text((x + 28, y0 + 18), t, font=get_font(38, True), fill=f"#{C.INK}")
        else:
            draw.rectangle((0, 0, 42, h), fill=f"#{C.GREEN}")
            draw.polygon([(1560, -60), (1920, -60), (1920, 120), (1500, 120)], fill=f"#{C.MIST}")
            draw.text((90, 55), spec.kicker, font=get_font(24, True), fill=f"#{C.GREEN_DARK}")
            draw_wrapped(draw, (90, 112), spec.title, get_font(47, True), f"#{C.INK}", 1300, 7)
            draw_wrapped(draw, (92, 215), spec.subtitle, get_font(27), f"#{C.MUTED}", 1450, 4)
            y = 355
            if spec.kind == "config":
                for i, metric in enumerate(("靶点\n20S Proteasome", "AI\n> 0.7", "Docking\n< -8.0", "Boron\n> 5%", "BNCT\n>= 30 ug/g")):
                    x = 130 + i * 330
                    draw_wrapped(draw, (x, 375), metric, get_font(36, True), f"#{[C.GREEN_DARK, C.BLUE, C.INK_2, C.AMBER, C.GREEN][i]}", 260, 6)
                y = 640
            elif spec.kind == "qa":
                for x, num, lab, col in [(150, "22", "passed", C.GREEN_DARK), (380, "2", "skipped", C.AMBER), (550, "1", "failed", C.RED)]:
                    draw.text((x, 360), num, font=get_font(86, True), fill=f"#{col}")
                    draw.text((x + 18, 465), lab, font=get_font(24), fill=f"#{C.MUTED}")
                y = 360
                for bullet in spec.bullets[1:]:
                    y = draw_wrapped(draw, (810, y), f"· {bullet}", get_font(32), f"#{C.INK}", 880, 8) + 14
                y = 790
            elif spec.kind == "pipeline":
                for i, step in enumerate(["preprocess", "filter", "train", "dock", "analyze"]):
                    x = 140 + i * 330
                    draw.polygon([(x, 365), (x + 250, 365), (x + 305, 435), (x + 250, 505), (x, 505), (x + 55, 435)], fill=f"#{C.GREEN_DARK if i < 2 else C.INK_2}")
                    draw.text((x + 60, 415), step, font=get_font(28, True), fill=f"#{C.WHITE}")
                y = 600
            elif spec.kind == "roadmap":
                for i, bullet in enumerate(spec.bullets):
                    x = 120 + (i % 3) * 560
                    y0 = 350 + (i // 3) * 230
                    label = bullet.split(". ", 1)[1] if ". " in bullet else bullet
                    draw.text((x, y0), str(i + 1), font=get_font(48, True), fill=f"#{C.GREEN_DARK}")
                    draw_wrapped(draw, (x + 70, y0 + 6), label, get_font(28, True), f"#{C.INK}", 430, 6)
                y = 900
            if spec.kind not in {"qa", "roadmap"}:
                for bullet in spec.bullets:
                    y = draw_wrapped(draw, (120, y), f"· {bullet}", get_font(32), f"#{C.INK}", 1500, 8) + 13
            draw.text((90, 1015), "AIDD Boron Drug Screening | 近期工作成果汇报", font=get_font(18), fill=f"#{C.MUTED}")
            draw.text((1780, 1015), f"{idx:02d}", font=get_font(22), fill=f"#{C.MUTED}")
        img.save(PREVIEW_DIR / f"slide_{idx:02d}.png")


def main() -> None:
    """Build all deck deliverables."""

    build_pptx()
    build_previews()
    print(str(PPTX_PATH).encode("unicode_escape").decode("ascii"))
    print(str(PREVIEW_DIR).encode("unicode_escape").decode("ascii"))


if __name__ == "__main__":
    main()
