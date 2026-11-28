"""Unified Intelligence Architecture Package for ECHO Intelligence."""

from backend.app.intelligence.schemas import (
    AnalyticalLayer,
    DirectionalStance,
    VolatilityRegime,
    DiscoveryCategory,
    IntelligenceEvidence,
    PriceTargetProbability,
    MultiHorizonTargetProbabilities,
    ScenarioOutcome,
    ModeADiscoveryOpportunity,
    ModeADiscoveryResponse,
    NewsIntelligenceItem,
    FundamentalIntelligence,
    SectorIntelligence,
    MacroIntelligence,
    ModeBDeepIntelligenceReport,
)
from backend.app.intelligence.news_engine import DeepNewsIntelligenceEngine
from backend.app.intelligence.fundamental_engine import FundamentalIntelligenceEngine
from backend.app.intelligence.macro_sector_engine import MacroSectorIntelligenceEngine
from backend.app.intelligence.probabilistic_engine import (
    compute_target_probabilities,
    generate_multi_horizon_distribution,
    generate_scenarios,
)
from backend.app.intelligence.fusion_engine import CrossLayerFusionEngine
from backend.app.intelligence.mode_a_discovery import ModeADiscoveryEngine
from backend.app.intelligence.mode_b_deep import ModeBDeepIntelligenceEngine

__all__ = [
    "AnalyticalLayer",
    "DirectionalStance",
    "VolatilityRegime",
    "DiscoveryCategory",
    "IntelligenceEvidence",
    "PriceTargetProbability",
    "MultiHorizonTargetProbabilities",
    "ScenarioOutcome",
    "ModeADiscoveryOpportunity",
    "ModeADiscoveryResponse",
    "NewsIntelligenceItem",
    "FundamentalIntelligence",
    "SectorIntelligence",
    "MacroIntelligence",
    "ModeBDeepIntelligenceReport",
    "DeepNewsIntelligenceEngine",
    "FundamentalIntelligenceEngine",
    "MacroSectorIntelligenceEngine",
    "CrossLayerFusionEngine",
    "ModeADiscoveryEngine",
    "ModeBDeepIntelligenceEngine",
    "compute_target_probabilities",
    "generate_multi_horizon_distribution",
    "generate_scenarios",
]
