"""Built-in curricula for Pakistani board / MDCAT / FSc students.

Weightages are approximate shares of total exam marks per topic, based on the
published subject distribution of each exam (e.g. MDCAT: Biology 68, Chemistry
54, Physics 54, English 18, Logical Reasoning 6 out of 200 MCQs) split across
the major syllabus chapters. They are planning aids, not official board data —
students can override mastery per topic, and custom topics can be supplied
through the API/CLI instead of a built-in curriculum.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Topic:
    id: str
    name: str
    subject: str
    weightage: float  # share of total exam marks, percent (0-100)
    difficulty: int  # 1 (easy) .. 5 (hard)
    est_hours: float  # hours to learn from zero to exam-ready

    def __post_init__(self) -> None:
        if not 0 < self.weightage <= 100:
            raise ValueError(f"weightage must be in (0, 100], got {self.weightage}")
        if not 1 <= self.difficulty <= 5:
            raise ValueError(f"difficulty must be 1..5, got {self.difficulty}")
        if self.est_hours <= 0:
            raise ValueError(f"est_hours must be positive, got {self.est_hours}")


@dataclass(frozen=True)
class Curriculum:
    key: str
    title: str
    exam_label: str
    total_marks: float
    topics: tuple[Topic, ...]

    @property
    def subjects(self) -> list[str]:
        seen: list[str] = []
        for t in self.topics:
            if t.subject not in seen:
                seen.append(t.subject)
        return seen

    def topic(self, topic_id: str) -> Topic:
        for t in self.topics:
            if t.id == topic_id:
                return t
        raise ValueError(f"unknown topic {topic_id!r} in curriculum {self.key!r}")

    def subject_weightage(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for t in self.topics:
            out[t.subject] = out.get(t.subject, 0.0) + t.weightage
        return out


def _t(id: str, name: str, subject: str, w: float, d: int, h: float) -> Topic:
    return Topic(id=id, name=name, subject=subject, weightage=w, difficulty=d, est_hours=h)


_MDCAT = Curriculum(
    key="mdcat",
    title="MDCAT (Medical & Dental College Admission Test)",
    exam_label="MDCAT",
    total_marks=200,
    topics=(
        # Biology — 68/200 MCQs = 34%
        _t("bio_cell", "Cell structure & function", "Biology", 5.0, 3, 10),
        _t("bio_genetics", "Genetics & inheritance", "Biology", 6.0, 4, 14),
        _t("bio_human_phys", "Human physiology (digestion, circulation, nervous)", "Biology", 8.0, 4, 18),
        _t("bio_plant", "Plant physiology & photosynthesis", "Biology", 4.0, 3, 9),
        _t("bio_ecology", "Ecology & evolution", "Biology", 3.5, 2, 7),
        _t("bio_micro", "Microbiology & immunity", "Biology", 4.0, 3, 8),
        _t("bio_repro", "Reproduction & development", "Biology", 3.5, 3, 8),
        # Chemistry — 54/200 = 27%
        _t("chem_physical", "Physical chemistry (stoichiometry, equilibrium, thermo)", "Chemistry", 9.0, 5, 20),
        _t("chem_organic", "Organic chemistry (hydrocarbons, functional groups)", "Chemistry", 10.0, 5, 22),
        _t("chem_inorganic", "Inorganic chemistry (periodic table, bonding)", "Chemistry", 8.0, 3, 14),
        # Physics — 54/200 = 27%
        _t("phy_mechanics", "Mechanics (motion, forces, energy)", "Physics", 9.0, 4, 18),
        _t("phy_electricity", "Electricity & magnetism", "Physics", 9.0, 5, 20),
        _t("phy_waves_optics", "Waves, sound & optics", "Physics", 5.0, 4, 12),
        _t("phy_modern", "Modern physics & thermodynamics", "Physics", 4.0, 3, 9),
        # English — 18/200 = 9%
        _t("eng_grammar", "English grammar & vocabulary", "English", 6.0, 2, 8),
        _t("eng_comprehension", "English comprehension", "English", 3.0, 2, 5),
        # Logical Reasoning — 6/200 = 3%
        _t("logic_reasoning", "Logical reasoning", "Logical Reasoning", 3.0, 2, 6),
    ),
)

_MATRIC = Curriculum(
    key="matric_science",
    title="Matric Science (Class 9-10, BISE boards)",
    exam_label="Matric board exams",
    total_marks=1100,
    topics=(
        _t("mat_physics", "Physics (kinematics, dynamics, electricity)", "Physics", 11.0, 4, 30),
        _t("mat_chemistry", "Chemistry (atomic structure, reactions, organic basics)", "Chemistry", 11.0, 4, 30),
        _t("mat_biology", "Biology (cell, human systems, genetics basics)", "Biology", 11.0, 3, 26),
        _t("mat_maths_algebra", "Mathematics — algebra & equations", "Mathematics", 8.0, 4, 24),
        _t("mat_maths_geometry", "Mathematics — geometry & trigonometry", "Mathematics", 6.0, 4, 18),
        _t("mat_english", "English (grammar, essay, comprehension)", "English", 14.0, 2, 20),
        _t("mat_urdu", "Urdu (adab, grammar, essay)", "Urdu", 14.0, 2, 18),
        _t("mat_islamiat", "Islamiat", "Islamiat", 9.0, 1, 10),
        _t("mat_pak_studies", "Pakistan Studies", "Pakistan Studies", 9.0, 1, 10),
        _t("mat_computer", "Computer Science (basics, programming intro)", "Computer Science", 7.0, 2, 12),
    ),
)

_FSC = Curriculum(
    key="fsc_pre_medical",
    title="FSc Pre-Medical (Class 11-12, BISE boards)",
    exam_label="FSc board exams",
    total_marks=1100,
    topics=(
        _t("fsc_bio_cell_genetics", "Biology — cell biology & genetics", "Biology", 10.0, 4, 26),
        _t("fsc_bio_human", "Biology — human physiology", "Biology", 10.0, 4, 26),
        _t("fsc_bio_plant_eco", "Biology — plant physiology & ecology", "Biology", 7.0, 3, 18),
        _t("fsc_chem_physical", "Chemistry — physical", "Chemistry", 9.0, 5, 26),
        _t("fsc_chem_organic", "Chemistry — organic", "Chemistry", 10.0, 5, 28),
        _t("fsc_chem_inorganic", "Chemistry — inorganic", "Chemistry", 8.0, 3, 20),
        _t("fsc_phy_mechanics", "Physics — mechanics & waves", "Physics", 9.0, 4, 24),
        _t("fsc_phy_electricity", "Physics — electricity, magnetism & modern physics", "Physics", 9.0, 5, 26),
        _t("fsc_english", "English (grammar, essay, comprehension)", "English", 10.0, 2, 16),
        _t("fsc_urdu", "Urdu (adab, grammar, essay)", "Urdu", 10.0, 2, 14),
        _t("fsc_islamiat", "Islamiat", "Islamiat", 8.0, 1, 10),
    ),
)

CURRICULA: dict[str, Curriculum] = {c.key: c for c in (_MDCAT, _MATRIC, _FSC)}


def get_curriculum(key: str) -> Curriculum:
    try:
        return CURRICULA[key]
    except KeyError:
        raise ValueError(
            f"unknown curriculum {key!r}; available: {sorted(CURRICULA)}"
        ) from None


def list_curricula() -> list[dict]:
    return [
        {
            "key": c.key,
            "title": c.title,
            "exam_label": c.exam_label,
            "total_marks": c.total_marks,
            "topic_count": len(c.topics),
            "subjects": c.subjects,
            "subject_weightage_pct": {k: round(v, 1) for k, v in c.subject_weightage().items()},
        }
        for c in CURRICULA.values()
    ]
