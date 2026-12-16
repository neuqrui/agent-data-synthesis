"""MiniMax-M4 / Forge V2.0 style within-group bounded joint length + turn penalty.

Penalizes redundant response token length and excessive interaction turns
relative to a low within-group quantile baseline among positive trajectories,
with strict ranking-preservation capping below the positive-negative reward gap.
"""

from __future__ import annotations

from collections import defaultdict
import numpy as np
import torch


def apply_group_length_turn_penalty(
    token_level_rewards: torch.Tensor,
    response_mask: torch.Tensor,
    uids: np.ndarray,
    num_turns: np.ndarray,
    *,
    max_penalty: float = 0.10,
    quantile: float = 0.25,
    pos_threshold: float = 0.50,
    len_weight: float = 0.50,
    turn_weight: float = 0.50,
) -> tuple[torch.Tensor, dict[str, float]]:
    """Apply bounded within-group joint length & turn penalty to outcome rewards.

    Args:
        token_level_rewards: (B, T) tensor of per-token rewards.
        response_mask: (B, T) binary mask of assistant-generated tokens.
        uids: (B,) array of prompt group IDs.
        num_turns: (B,) array of interaction turn counts per trajectory.
        max_penalty: Upper bound delta on penalty magnitude.
        quantile: Low within-group quantile baseline (e.g. 0.25).
        pos_threshold: Minimum raw reward to be treated as a positive trajectory.
        len_weight: Weight on normalized excess length.
        turn_weight: Weight on normalized excess turns.

    Returns:
        (shaped_rewards, metrics_dict)
    """
    if max_penalty <= 0.0:
        return token_level_rewards, {}

    w_sum = len_weight + turn_weight
    w_len = len_weight / w_sum if w_sum > 0 else 0.5
    w_turn = turn_weight / w_sum if w_sum > 0 else 0.5

    shaped = token_level_rewards.clone()
    raw_scores = token_level_rewards.sum(dim=-1).detach().cpu().numpy().astype(np.float64)
    resp_lens = response_mask.sum(dim=-1).detach().cpu().numpy().astype(np.float64)
    turns_arr = np.asarray(num_turns, dtype=np.float64)

    groups: dict[object, list[int]] = defaultdict(list)
    for i, u in enumerate(uids):
        groups[u].append(i)

    penalties = np.zeros(len(raw_scores), dtype=np.float64)
    applied_count = 0

    for idxs in groups.values():
        pos_idxs = [i for i in idxs if raw_scores[i] >= pos_threshold]
        neg_idxs = [i for i in idxs if raw_scores[i] < pos_threshold]
        if len(pos_idxs) < 2:
            continue

        pos_lens = np.array([resp_lens[i] for i in pos_idxs], dtype=np.float64)
        pos_turns = np.array([turns_arr[i] for i in pos_idxs], dtype=np.float64)

        l_q = float(np.quantile(pos_lens, quantile))
        t_q = float(np.quantile(pos_turns, quantile))
        l_max = float(np.max(pos_lens))
        t_max = float(np.max(pos_turns))

        l_denom = max(l_max - l_q, l_q, 1.0)
        t_denom = max(t_max - t_q, t_q, 1.0)

        # Strict ranking preservation: never invert positive vs negative trajectories
        if neg_idxs:
            gap = float(min(raw_scores[i] for i in pos_idxs) - max(raw_scores[i] for i in neg_idxs))
            eff_cap = min(max_penalty, 0.5 * max(0.0, gap))
        else:
            eff_cap = max_penalty

        if eff_cap <= 0.0:
            continue

        for i in pos_idxs:
            p_len = float(np.clip((resp_lens[i] - l_q) / l_denom, 0.0, 1.0))
            p_turn = float(np.clip((turns_arr[i] - t_q) / t_denom, 0.0, 1.0))
            pen = eff_cap * (w_len * p_len + w_turn * p_turn)
            if pen <= 0.0:
                continue
            # Subtract penalty on the last active response token (or final token fallback)
            valid_pos = torch.nonzero(response_mask[i] > 0, as_tuple=False)
            tok_idx = int(valid_pos[-1].item()) if valid_pos.numel() > 0 else (shaped.shape[1] - 1)
            shaped[i, tok_idx] = shaped[i, tok_idx] - pen
            penalties[i] = pen
            applied_count += 1

    shaped_scores = shaped.sum(dim=-1).detach().cpu().numpy().astype(np.float64)
    metrics = {
        "length_turn_penalty/mean": float(np.mean(penalties)) if len(penalties) else 0.0,
        "length_turn_penalty/max": float(np.max(penalties)) if len(penalties) else 0.0,
        "length_turn_penalty/applied_ratio": float(applied_count / max(1, len(penalties))),
        "length_turn_penalty/raw_reward_mean": float(np.mean(raw_scores)) if len(raw_scores) else 0.0,
        "length_turn_penalty/shaped_reward_mean": float(np.mean(shaped_scores)) if len(shaped_scores) else 0.0,
    }
    return shaped, metrics
