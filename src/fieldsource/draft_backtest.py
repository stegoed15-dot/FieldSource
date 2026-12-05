"""Test draft rankings on past seasons by simulating drafts.

For a past season T, each ranking method ranks the players on that season's club lists using
only data from before T. Ten teams then snake-draft a 22-player squad (5 DEF, 7 MID, 1 RUC,
5 FWD starting, 4 on the bench). One team drafts with the method being tested, the other
nine with a rival method, and every team's best possible lineup is scored each round from
what players actually scored. Repeating for every draft slot and season shows which method
builds stronger teams.

For keeper rankings the drafted squads are kept for five seasons (no trades or new players)
and seasons are weighted 1, 0.85, 0.7, 0.55, 0.4, matching the keeper value.
"""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd

from . import draft

STARTERS = {"DEF": 5, "MID": 7, "RUC": 1, "FWD": 5}
SQUAD = 22
AFL_POSITION = {"MIDFIELDER": "MID", "MIDFIELDER_FORWARD": "MID/FWD", "KEY_FORWARD": "FWD",
                "MEDIUM_FORWARD": "FWD", "KEY_DEFENDER": "DEF", "MEDIUM_DEFENDER": "DEF",
                "RUCK": "RUC", "FORWARD": "FWD", "DEFENDER": "DEF"}


def lineup_points(roster: list, pts: dict, positions: dict, starters=STARTERS) -> float:
    """Best lineup score for one round: highest scorers first, each into the open position
    that is scarcest."""
    open_ = dict(starters)
    total = 0.0
    for pid in sorted(roster, key=lambda p: -pts.get(p, 0.0)):
        if pts.get(pid, 0.0) <= 0:
            break
        elig = [p for p in str(positions.get(pid, "")).split("/") if open_.get(p, 0) > 0]
        if elig:
            slot = min(elig, key=lambda p: open_[p] / starters[p])
            open_[slot] -= 1
            total += pts[pid]
    return total


def _fills_need(pid, roster, positions, starters):
    """Whether adding `pid` reduces the number of empty starting spots."""
    def empty(r):
        open_ = dict(starters)
        for p in r:
            elig = [x for x in str(positions.get(p, "")).split("/") if open_.get(x, 0) > 0]
            if elig:
                open_[min(elig, key=lambda x: open_[x] / starters[x])] -= 1
        return sum(open_.values())
    return empty(roster + [pid]) < empty(roster)


def snake_draft(boards: list[list], positions: dict, squad=SQUAD, starters=STARTERS, max_ruc=3) -> list[list]:
    teams = len(boards)
    rosters = [[] for _ in range(teams)]
    taken = set()
    ptr = [0] * teams
    n_start = sum(starters.values())
    for rnd in range(squad):
        order = range(teams) if rnd % 2 == 0 else range(teams - 1, -1, -1)
        for t in order:
            board = boards[t]
            left = squad - len(rosters[t])
            open_now = _open_spots(rosters[t], positions, starters)
            must_fill = left <= open_now
            i = ptr[t]
            pick = None
            for pid in board[i:]:
                if pid in taken:
                    continue
                pos = str(positions.get(pid, ""))
                if pos == "RUC" and sum(str(positions.get(p, "")) == "RUC" for p in rosters[t]) >= max_ruc:
                    continue
                if must_fill and not _fills_need(pid, rosters[t], positions, starters):
                    continue
                pick = pid
                break
            if pick is None:
                continue
            rosters[t].append(pick)
            taken.add(pick)
            while ptr[t] < len(board) and board[ptr[t]] in taken:
                ptr[t] += 1
    return rosters


def _open_spots(roster, positions, starters):
    open_ = dict(starters)
    for p in roster:
        elig = [x for x in str(positions.get(p, "")).split("/") if open_.get(x, 0) > 0]
        if elig:
            open_[min(elig, key=lambda x: open_[x] / starters[x])] -= 1
    return sum(open_.values())


def season_scores(rosters, round_points: dict, positions) -> np.ndarray:
    """Total of each team's best lineup over every round of a season."""
    out = np.zeros(len(rosters))
    for pts in round_points.values():
        for i, r in enumerate(rosters):
            out[i] += lineup_points(r, pts, positions)
    return out


def round_points(df: pd.DataFrame, season: int) -> dict:
    s = draft.home_and_away(df[df.season == season])
    return {r: g.groupby("player_id").points.sum().to_dict() for r, g in s.groupby("round")}


def head_to_head(test_board: list, rival_board: list, positions: dict, seasons_points: list[dict],
                 weights=(1.0,), teams=10) -> float:
    """Average, over every draft slot, of the test team's (weighted) points minus the average
    of the nine rival teams."""
    diffs = []
    for slot in range(teams):
        boards = [rival_board] * teams
        boards[slot] = test_board
        rosters = snake_draft(boards, positions)
        total = np.zeros(teams)
        for w, rp in zip(weights, seasons_points):
            total += w * season_scores(rosters, rp, positions)
        others = np.delete(total, slot).mean()
        diffs.append(total[slot] - others)
    return float(np.mean(diffs))


def history_players(df: pd.DataFrame, linked: pd.DataFrame, details: pd.DataFrame) -> pd.DataFrame:
    """Every player in the stats or club lists, with positions (AFL Fantasy where known, else
    from the club's listed position) and date of birth."""
    last = details.sort_values("season").groupby("player_id").tail(1).set_index("player_id")
    ids = pd.Index(pd.unique(pd.concat([df.player_id, details.player_id])), name="player_id")
    lk = linked.set_index("player_id")
    out = pd.DataFrame(index=ids)
    out["positions"] = lk.positions.reindex(ids).fillna(last.afl_position.reindex(ids).map(AFL_POSITION))
    dob = pd.to_datetime(last.dob.reindex(ids), errors="coerce").dt.strftime("%Y-%m-%d")
    out["dob"] = lk.dob.reindex(ids).fillna(dob)
    out["current_team"] = ""
    return out.reset_index()


def compare(df, players, details, seasons, keeper=False, league=draft.League()) -> pd.DataFrame:
    """Five teams drafting with our ranking against five drafting by last season's average.
    Returns the average points per round per team our teams scored above theirs."""
    lists = {int(s): set(g.player_id) for s, g in details.groupby("season")}
    positions = players.set_index("player_id").positions.to_dict()
    rows = []
    for T in seasons:
        before = df[df.season < T]
        pool = players[players.player_id.isin(lists.get(T, set())) & players.positions.notna()]
        red, keep, _ = draft.rankings(before, pool, T, league, details=details[details.season <= T])
        ours = list((keep if keeper else red).index)
        last = draft.season_table(before)
        last = last[(last.season == T - 1) & (last.games >= 5)].set_index("player_id").avg
        naive = list(last.reindex(pool.player_id).dropna().sort_values(ascending=False).index)
        horizon = len(draft.KEEPER_DISCOUNT) if keeper else 1
        pts = [round_points(df, T + k) for k in range(horizon) if (df.season == T + k).any()]
        edge = five_v_five(ours, naive, positions, pts, draft.KEEPER_DISCOUNT[:len(pts)])
        rows.append({"season": T, "kind": "keeper" if keeper else "redraft",
                     "seasons_scored": len(pts), "edge_per_round": round(edge / sum(len(p) for p in pts), 1)})
    return pd.DataFrame(rows)


def run(df: pd.DataFrame, positions: dict, methods: dict[str, Callable[[int], list]],
        seasons: list[int], rival: str, keeper=False) -> pd.DataFrame:
    """methods: name -> function(season) returning a ranked list of player ids."""
    rows = []
    for T in seasons:
        horizon = len(draft.KEEPER_DISCOUNT) if keeper else 1
        pts = [round_points(df, T + k) for k in range(horizon) if (df.season == T + k).any()]
        weights = draft.KEEPER_DISCOUNT[:len(pts)]
        boards = {name: f(T) for name, f in methods.items()}
        for name, board in boards.items():
            if name == rival:
                continue
            diff = head_to_head(board, boards[rival], positions, pts, weights)
            rows.append({"season": T, "method": name, "rival": rival, "edge": diff,
                         "per_round": diff / max(1, sum(len(p) for p in pts))})
    return pd.DataFrame(rows)


def five_v_five(board_a: list, board_b: list, positions: dict, seasons_points: list[dict],
                weights=(1.0,), teams=10) -> float:
    """Five teams draft with each board, alternating slots, then swapped; returns the average
    points per team of the A teams minus the B teams."""
    diffs = []
    for flip in (0, 1):
        boards = [board_a if (i + flip) % 2 == 0 else board_b for i in range(teams)]
        rosters = snake_draft(boards, positions)
        total = np.zeros(teams)
        for w, rp in zip(weights, seasons_points):
            total += w * season_scores(rosters, rp, positions)
        a = [total[i] for i in range(teams) if boards[i] is board_a]
        b = [total[i] for i in range(teams) if boards[i] is board_b]
        diffs.append(np.mean(a) - np.mean(b))
    return float(np.mean(diffs))
