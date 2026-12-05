class ModalityDecisionResolver:
    """Conservatively combine modality and conflict verdicts."""

    VALID_MODALITY = {
        "PASS",
        "REJECT",
        "NOT_APPLICABLE",
    }

    VALID_CONFLICT = {
        "CONFLICT",
        "NO_CONFLICT",
        "UNKNOWN",
    }

    EXPLICIT_REJECTION_REASONS = {
        "mandatory_overstatement",
        "negation_conflict",
    }

    def resolve(
        self,
        modality_result,
        conflict_result,
        *,
        source_features=None,
        fact_features=None,
    ):
        if not isinstance(modality_result, dict):
            raise TypeError("modality_result must be a dict")

        if not isinstance(conflict_result, dict):
            raise TypeError("conflict_result must be a dict")

        modality_verdict = modality_result.get("verdict")
        modality_reason = modality_result.get("reason")
        conflict_verdict = conflict_result.get("verdict")

        if modality_verdict not in self.VALID_MODALITY:
            raise ValueError("Invalid modality verdict")

        if not isinstance(modality_reason, str):
            raise ValueError("Invalid modality reason")

        if not modality_reason.strip():
            raise ValueError("Empty modality reason")

        if conflict_verdict not in self.VALID_CONFLICT:
            raise ValueError("Invalid conflict verdict")

        feature_conflict = None

        if source_features is not None or fact_features is not None:
            for features in (source_features, fact_features):
                if not isinstance(features, dict):
                    raise TypeError("Both feature sets must be dictionaries")

                if features.get("modality") not in {
                    "MUST", "SHOULD", "MAY", "NONE"
                }:
                    raise ValueError("Invalid feature modality")

                for key in ("negated", "conditional", "exception"):
                    if not isinstance(features.get(key), bool):
                        raise ValueError(f"Invalid feature: {key}")

            if source_features["negated"] != fact_features["negated"]:
                feature_conflict = "negation_conflict"

            elif (
                fact_features["modality"] == "MUST"
                and source_features["modality"] != "MUST"
            ):
                feature_conflict = "mandatory_overstatement"

            elif (
                source_features["conditional"]
                and not fact_features["conditional"]
            ):
                feature_conflict = "conditional_requirement_removed"

            elif (
                source_features["exception"]
                and not fact_features["exception"]
            ):
                feature_conflict = "exception_removed"

        if feature_conflict is not None:
            verdict = "REJECT"
            reason = feature_conflict

        elif conflict_verdict == "CONFLICT":
            verdict = "REJECT"
            reason = "explicit_conflict_detected"

        elif (
            modality_verdict == "REJECT"
            and modality_reason in self.EXPLICIT_REJECTION_REASONS
        ):
            verdict = "REJECT"
            reason = modality_reason

        elif (
            modality_verdict == "REJECT"
            and modality_reason == "no_matching_source_statement"
        ):
            verdict = "NOT_APPLICABLE"
            reason = "insufficient_evidence_for_explicit_conflict"

        else:
            verdict = modality_verdict
            reason = modality_reason

        return {
            "verdict": verdict,
            "reason": reason,
            "modality_verdict": modality_verdict,
            "conflict_verdict": conflict_verdict,
        }
