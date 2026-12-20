"""Laptop 1 RL Pre-Decision Advisor Agent (Shadow Mode)."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from shared.event_envelope import EventEnvelope, build_event_envelope
from shared.subjects import AUTOSRE_RL_ADVISORY

FEATURE_SCHEMA_VERSION = "features-v3"
POLICY_VERSION = "policy-v1"
REWARD_SCHEMA_VERSION = "reward-v1"
ROLE = "PRE_DECISION"
OPERATING_MODE = "SHADOW"

KNOWN_ACTION_VOCABULARY = [
    "RESTART_POD",
    "SCALE_UP_REPLICAS",
    "FLUSH_CACHE",
    "FLUSH_THREAD_POOL",
    "FAILOVER_DB_REPLICA",
    "DATABASE_TUNE",
    "NO_ACTION",
]

CAPABILITY_MAPPING = {
    "RESTART_POD": "kubernetes.pod.restart",
    "SCALE_UP_REPLICAS": "kubernetes.scale",
    "FLUSH_CACHE": "redis.flush.cache",
    "FLUSH_THREAD_POOL": "service.threadpool.flush",
    "FAILOVER_DB_REPLICA": "postgres.failover",
    "DATABASE_TUNE": "postgres.setting.update",
    "NO_ACTION": None,
}


class Laptop1RLAdvisor:
    """Pre-decision RL Advisory Agent running on Laptop 1 in shadow mode."""

    def __init__(self, policy_version: str = POLICY_VERSION):
        self.policy_version = policy_version

    def evaluate(
        self,
        phase1_summary: dict[str, Any],
        phase2_summary: dict[str, Any],
        feature_vector: dict[str, Any] | list[float] | None = None,
    ) -> dict[str, Any]:
        """Compute advisory recommendation based on Phase 1/2 outputs."""
        features = feature_vector or self._extract_features(phase1_summary, phase2_summary)
        feature_json = json.dumps(features, sort_keys=True)
        feature_hash = hashlib.sha256(feature_json.encode("utf-8")).hexdigest()

        # Deterministic advisory synthesis matching action vocabulary
        selected_diagnosis = phase2_summary.get("selected_diagnosis", "")
        recommended_class = phase2_summary.get("recommended_action_class", "")

        policy_action = "NO_ACTION"
        if "RESTART" in str(recommended_class).upper() or "RESTART" in str(selected_diagnosis).upper():
            policy_action = "RESTART_POD"
        elif "SCALE" in str(recommended_class).upper():
            policy_action = "SCALE_UP_REPLICAS"
        elif "CACHE" in str(recommended_class).upper() or "REDIS" in str(selected_diagnosis).upper():
            policy_action = "FLUSH_CACHE"
        elif "TUNE" in str(recommended_class).upper() or "POSTGRES" in str(selected_diagnosis).upper():
            policy_action = "DATABASE_TUNE"
        elif "DATABASE" in str(selected_diagnosis).upper():
            policy_action = "FAILOVER_DB_REPLICA"

        execution_capability = CAPABILITY_MAPPING.get(policy_action)
        advisory_confidence = float(phase2_summary.get("confidence", 0.85))

        return {
            "role": ROLE,
            "operating_mode": OPERATING_MODE,
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "policy_version": self.policy_version,
            "reward_schema_version": REWARD_SCHEMA_VERSION,
            "policy_action": policy_action,
            "execution_capability": execution_capability,
            "advisory_decision": policy_action,  # backward compatibility alias
            "advisory_confidence": advisory_confidence,
            "feature_hash": feature_hash,
            "feature_vector": features,
            "action_vocabulary": KNOWN_ACTION_VOCABULARY,
        }

    def _extract_features(self, p1: dict[str, Any], p2: dict[str, Any]) -> dict[str, Any]:
        return {
            "anomaly_severity": p1.get("severity", "UNKNOWN"),
            "detection_confidence": p1.get("detection_confidence", 0.0),
            "target_service": p1.get("detected_service", "unknown"),
            "risk_class": p2.get("risk_class", "UNKNOWN"),
            "phase2_confidence": p2.get("confidence", 0.0),
        }


def build_rl_advisory_event(
    incident_id: str,
    phase1_summary: dict[str, Any],
    phase2_summary: dict[str, Any],
    root_event_id: str,
    parent_event_id: str,
    correlation_id: str,
    feature_vector: dict[str, Any] | None = None,
) -> EventEnvelope:
    advisor = Laptop1RLAdvisor()
    advisory_output = advisor.evaluate(phase1_summary, phase2_summary, feature_vector)

    return build_event_envelope(
        event_type=AUTOSRE_RL_ADVISORY,
        incident_id=incident_id,
        phase="phase2_rl_advisory",
        component="rl_advisor",
        payload=advisory_output,
        correlation_id=correlation_id,
        root_event_id=root_event_id,
        parent_event_id=parent_event_id,
        status="SUCCESS",
        metrics={"advisory_confidence": advisory_output["advisory_confidence"]},
    )
