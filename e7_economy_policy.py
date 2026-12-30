"""E7 arithmetic only: no storage, clock, model, evidence or reward authority.

No prices, rates, LDP thresholds or historical curve are inferred/defaulted.
Callers supply an explicitly confirmed rule plus independently admitted source
units.  All monetary/energy computations are exact rational quantities.  A
missing rule or independently unconfigured sub-rule is distinct from zero.
"""

from fractions import Fraction
import re


class PolicyError(ValueError):
    """Invalid or unsupported economy rule/input, with no partial result."""


KINDS = ("E", "M", "R", "C")
BASES = {
    "E": "qualified-discovery-count",
    "M": "dp-v1-raw",
    "R": "dp-v1-raw",
    "C": "qualified-relation-count",
}
HISTORICAL_BASIS = "verified-historical-unit-count"
CORRECTION_POLICIES = ("pending", "preserve", "reduce-unused")
_DECIMAL = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,3})?\Z")


def fraction(value, name="quantity"):
    """Accept exact decimal text, int, Fraction, or canonical JSON ratio.

    JSON floats and bools are rejected, not rounded. An authority adapting
    legacy finite numeric values must explicitly use their decimal text.
    """
    try:
        if type(value) is int:
            result = Fraction(value)
        elif isinstance(value, Fraction):
            result = value
        elif isinstance(value, str) and len(value) <= 96 and _DECIMAL.fullmatch(value):
            result = Fraction(value)
        elif (
            isinstance(value, dict)
            and set(value) == {"numerator", "denominator"}
            and type(value["numerator"]) is int
            and type(value["denominator"]) is int
            and value["denominator"] > 0
        ):
            result = Fraction(value["numerator"], value["denominator"])
        else:
            raise PolicyError(f"{name}: exact quantity required")
    except (ValueError, ZeroDivisionError, OverflowError) as exc:
        raise PolicyError(f"{name}: invalid exact quantity") from exc
    # Technical input bound, not a gameplay balance/cap.
    if max(result.numerator.bit_length(), result.denominator.bit_length()) > 4096:
        raise PolicyError(f"{name}: exact quantity too large")
    return result


def exact(value):
    """Canonical JSON rational, always reduced with positive denominator."""
    value = fraction(value)
    return {"numerator": value.numerator, "denominator": value.denominator}


def _quantity(value, name, positive=False):
    result = fraction(value, name)
    if result < 0 or (positive and result == 0):
        raise PolicyError(f"{name}: {'positive' if positive else 'nonnegative'} quantity required")
    return result


def _record(value, name):
    if not isinstance(value, dict):
        raise PolicyError(f"{name}: object required")
    return value


def _list(value, name):
    if not isinstance(value, (list, tuple)):
        raise PolicyError(f"{name}: list required")
    return value


def _key(record, key, name):
    if key not in record:
        raise PolicyError(f"{name}.{key}: explicit value required")
    return record[key]


def _text(value, name):
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise PolicyError(f"{name}: nonempty text required")
    return value


def validate_rule(policy):
    """Return a new JSON-compatible normalized confirmed rule or None.

    Economy arithmetic validates only its own fields. Workspace authorization,
    ownership, version CAS, names, town/prosperity configuration and evidence
    eligibility must be validated by the caller, not by this pure helper.
    """
    if policy is None:
        return None
    policy = _record(policy, "rule")
    if policy.get("confirmed") is not True:
        raise PolicyError("rule.confirmed: explicit confirmation required")
    version = _text(_key(policy, "version", "rule"), "rule.version")
    rewards = _record(_key(policy, "rewards", "rule"), "rule.rewards")
    if set(rewards) != set(KINDS):
        raise PolicyError("rule.rewards: explicit E/M/R/C entries (null allowed) required")
    normalized_rewards = {}
    for kind in KINDS:
        source = rewards[kind]
        if source is None:
            normalized_rewards[kind] = None
            continue
        name = f"rule.rewards.{kind}"
        source = _record(source, name)
        if set(source) != {"basis", "immediatePerUnit", "energyPerUnit"}:
            raise PolicyError(f"{name}: explicit basis and two rates required")
        if source["basis"] != BASES[kind]:
            raise PolicyError(f"{name}.basis: unsupported or ambiguous source units")
        normalized_rewards[kind] = {
            "basis": source["basis"],
            "immediatePerUnit": exact(_quantity(source["immediatePerUnit"], name + ".immediatePerUnit")),
            "energyPerUnit": exact(_quantity(source["energyPerUnit"], name + ".energyPerUnit")),
        }
    if not any(entry is not None for entry in normalized_rewards.values()):
        raise PolicyError("rule.rewards: at least one explicitly configured category required")
    exchange = exact(_quantity(_key(policy, "resourcePerEnergy", "rule"), "rule.resourcePerEnergy", True))

    stages = _list(_key(policy, "stages", "rule"), "rule.stages")
    if len(stages) < 2 or len(stages) > 256:
        raise PolicyError("rule.stages: finite ordered stage list with at least two stages required")
    normalized_stages = []
    last_threshold, last_speed = None, None
    for index, item in enumerate(stages):
        name = f"rule.stages[{index}]"
        item = _record(item, name)
        if type(item.get("stageId")) is not int or item["stageId"] != index:
            raise PolicyError(f"{name}.stageId: sequential stage identifiers starting at zero required")
        threshold = _quantity(_key(item, "minLdp", name), name + ".minLdp")
        speed = _quantity(_key(item, "speedPerSecond", name), name + ".speedPerSecond", True)
        if index == 0 and threshold != 0:
            raise PolicyError("rule.stages[0].minLdp: initial stage must start at zero")
        if index and (threshold <= last_threshold or speed < last_speed):
            raise PolicyError(f"{name}: increasing threshold and nondecreasing speed required")
        label = _text(_key(item, "label", name), name + ".label")
        stage = {
            "stageId": index, "label": label,
            "minLdp": exact(threshold), "speedPerSecond": exact(speed),
        }
        if "appearanceKey" in item:
            stage["appearanceKey"] = _text(item["appearanceKey"], name + ".appearanceKey")
        normalized_stages.append(stage)
        last_threshold, last_speed = threshold, speed

    historical = policy.get("historical")
    normalized_historical = None
    if historical is not None:
        name = "rule.historical"
        historical = _record(historical, name)
        if _key(historical, "basis", name) != HISTORICAL_BASIS:
            raise PolicyError(f"{name}.basis: verified historical unit count required")
        cap = _quantity(_key(historical, "maxInitialResource", name), name + ".maxInitialResource")
        initial_energy = _quantity(_key(historical, "initialEnergyPerRaw", name), name + ".initialEnergyPerRaw")
        if initial_energy != 0:
            raise PolicyError(f"{name}.initialEnergyPerRaw: nonzero pending confirmed combined resource/energy cap")
        tiers = _list(_key(historical, "tiers", name), name + ".tiers")
        if len(tiers) < 2 or len(tiers) > 256:
            raise PolicyError(f"{name}.tiers: explicit finite piecewise diminishing curve required")
        normalized_tiers = []
        previous_upper, previous_ldp, previous_resource = Fraction(0), None, None
        strict_drop = False
        for index, tier in enumerate(tiers):
            tier_name = f"{name}.tiers[{index}]"
            tier = _record(tier, tier_name)
            if set(tier) != {"upTo", "ldpPerRaw", "resourcePerRaw"}:
                raise PolicyError(f"{tier_name}: exact upper limit and two slopes required")
            upper = tier["upTo"]
            if index == len(tiers) - 1:
                if upper is not None:
                    raise PolicyError(f"{tier_name}.upTo: last tier must be open ended")
            else:
                upper = _quantity(upper, tier_name + ".upTo", True)
                if upper <= previous_upper:
                    raise PolicyError(f"{tier_name}.upTo: strictly increasing")
            ldp = _quantity(tier["ldpPerRaw"], tier_name + ".ldpPerRaw")
            resource = _quantity(tier["resourcePerRaw"], tier_name + ".resourcePerRaw")
            if index:
                if ldp > previous_ldp or resource > previous_resource:
                    raise PolicyError(f"{tier_name}: slopes may not increase")
                strict_drop |= ldp < previous_ldp
            normalized_tiers.append({
                "upTo": None if upper is None else exact(upper),
                "ldpPerRaw": exact(ldp), "resourcePerRaw": exact(resource),
            })
            previous_upper, previous_ldp, previous_resource = upper, ldp, resource
        if not strict_drop:
            raise PolicyError(f"{name}.tiers: diminishing LDP marginal rate required")
        normalized_historical = {
            "basis": HISTORICAL_BASIS, "tiers": normalized_tiers,
            "maxInitialResource": exact(cap), "initialEnergyPerRaw": exact(initial_energy),
        }
    correction = policy.get("unconvertedCorrectionPolicy")
    if correction is not None and correction not in CORRECTION_POLICIES:
        raise PolicyError("rule.unconvertedCorrectionPolicy: unsupported correction policy")

    return {
        **policy, "version": version, "confirmed": True, "rewards": normalized_rewards,
        "resourcePerEnergy": exchange, "stages": normalized_stages,
        "historical": normalized_historical, "unconvertedCorrectionPolicy": correction,
    }


def mint_amount(kind, rawAmount, policy):
    """Reward entitlement of a single already-authorized contribution unit.

    No evidence is admitted or processed here. Caller must ensure one source
    contribution is never minted twice or categorized twice (e.g. practice/M).
    """
    if kind not in KINDS:
        raise PolicyError("unsupported contribution kind")
    raw = _quantity(rawAmount, "rawAmount")
    if kind in ("E", "C") and raw not in (0, 1):
        raise PolicyError("E/C qualification source is one actual unit (or zero after correction)")
    policy = validate_rule(policy)
    entry = policy["rewards"][kind] if policy is not None else None
    if entry is None:
        return {
            "status": "unconfigured", "basis": None, "immediate": None, "energy": None,
            "resourcePerEnergy": None, "ruleVersion": policy["version"] if policy else None,
        }
    return {
        "status": "ready", "basis": entry["basis"],
        "immediate": exact(raw * fraction(entry["immediatePerUnit"])),
        "energy": exact(raw * fraction(entry["energyPerUnit"])),
        "resourcePerEnergy": policy["resourcePerEnergy"], "ruleVersion": policy["version"],
    }


def core_stage(ldp, policy):
    """Current/next stage and exact remaining LDP; never invents a stage."""
    policy = validate_rule(policy)
    if policy is None or ldp is None:
        return {
            "status": "unconfigured" if policy is None else "pending",
            "currentStage": None, "nextStage": None, "remainingLdp": None,
            "speedPerSecond": None,
        }
    ldp = _quantity(ldp, "ldp")
    stages = policy["stages"]
    chosen = max(i for i, stage in enumerate(stages) if fraction(stage["minLdp"]) <= ldp)
    current = stages[chosen]
    following = stages[chosen + 1] if chosen + 1 < len(stages) else None
    return {
        "status": "ready", "currentStage": current, "nextStage": following,
        "remainingLdp": exact(fraction(following["minLdp"]) - ldp) if following else None,
        "speedPerSecond": current["speedPerSecond"],
    }


def convert(lots, elapsedSeconds, speedPerSecond):
    """Convert ordered finite FIFO energy lots at the supplied effective speed.

    Each lot freezes its exchange rate when issued. Calling separately for time
    segments on opposite sides of an upgrade or rule change preserves exactly
    the same eventual output. A zero budget consumes nothing. Negative elapsed
    time is invalid; the ledger must never backdate its settlement watermark.
    """
    elapsed = _quantity(elapsedSeconds, "elapsedSeconds")
    speed = _quantity(speedPerSecond, "speedPerSecond")
    budget = elapsed * speed
    segments, updated, seen = [], [], set()
    converted_total, resource_total = Fraction(0), Fraction(0)
    for index, lot in enumerate(_list(lots, "lots")):
        name = f"lots[{index}]"
        lot = _record(lot, name)
        lot_id = _text(_key(lot, "lotId", name), name + ".lotId")
        if lot_id in seen:
            raise PolicyError("duplicate energy lot")
        seen.add(lot_id)
        remaining = _quantity(_key(lot, "remainingEnergy", name), name + ".remainingEnergy")
        exchange = _quantity(_key(lot, "resourcePerEnergy", name), name + ".resourcePerEnergy", True)
        amount = min(budget, remaining)
        income = amount * exchange
        if amount > 0:
            segments.append({
                "lotId": lot_id, "convertedEnergy": exact(amount), "resourceIncome": exact(income),
            })
        budget -= amount
        converted_total += amount
        resource_total += income
        updated.append({
            **lot, "remainingEnergy": exact(remaining - amount), "resourcePerEnergy": exact(exchange),
        })
    return {
        "lots": updated, "segments": segments,
        "convertedEnergy": exact(converted_total), "resourceIncome": exact(resource_total),
    }


def historical_fold(evidence, policy):
    """Whole verified historical set entitlement; not remaining spendable balance.

    The ledger subtracts cumulative historical issuance from this target, never
    the current balance. Canonical proof IDs and actual eligible historical
    unit classification must be established by the authority before calling.
    """
    policy = validate_rule(policy)
    historical = policy["historical"] if policy else None
    if historical is None:
        return {
            "status": "unconfigured", "canonicalIds": None, "totalRaw": None,
            "initialLdp": None, "initialResource": None, "initialEnergy": None,
        }
    unique = set()
    for index, item in enumerate(_list(evidence, "evidence")):
        name = f"evidence[{index}]"
        item = _record(item, name)
        identity = _text(_key(item, "id", name), name + ".id")
        raw = _quantity(_key(item, "raw", name), name + ".raw")
        if raw != 1:
            raise PolicyError(f"{name}.raw: one verified historical unit per canonical ID required")
        unique.add(identity)
    total = Fraction(len(unique))
    initial_ldp, initial_resource, previous = Fraction(0), Fraction(0), Fraction(0)
    for tier in historical["tiers"]:
        upper = total if tier["upTo"] is None else min(total, fraction(tier["upTo"]))
        width = max(Fraction(0), upper - previous)
        initial_ldp += width * fraction(tier["ldpPerRaw"])
        initial_resource += width * fraction(tier["resourcePerRaw"])
        previous = upper
        if previous >= total:
            break
    initial_resource = min(initial_resource, fraction(historical["maxInitialResource"]))
    return {
        "status": "ready", "canonicalIds": sorted(unique), "totalRaw": exact(total),
        "initialLdp": exact(initial_ldp), "initialResource": exact(initial_resource),
        "initialEnergy": exact(total * fraction(historical["initialEnergyPerRaw"])),
    }
