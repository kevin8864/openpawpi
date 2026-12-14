"""Self-contained PyTorch PPO trainer for OpenPawPi 8-DOF Motion Policy Packs (Mac M1-M4 / CPU / CUDA / Colab)."""
from __future__ import annotations

import argparse
import json
import os
import platform
import time
from pathlib import Path
from typing import Any, Dict, List

import imageio.v2 as imageio
import numpy as np
import torch
import torch.nn as nn

from .env import PuppyPiTrotEnv
from .policy_runner import (
    DEFAULT_STANDING_JOINTS,
    HARD_JOINT_MAX,
    HARD_JOINT_MIN,
    HARD_MAX_DELTA,
    PolicyRunner,
    validate_policy_json,
)


class ActorCritic(nn.Module):
    def __init__(self, obs_dim: int = 20, act_dim: int = 8, hidden: int = 48):
        super().__init__()
        self.actor = nn.Sequential(
            nn.Linear(obs_dim, hidden),
            nn.Tanh(),
            nn.Linear(hidden, hidden),
            nn.Tanh(),
            nn.Linear(hidden, act_dim),
        )
        self.critic = nn.Sequential(
            nn.Linear(obs_dim, hidden),
            nn.Tanh(),
            nn.Linear(hidden, hidden),
            nn.Tanh(),
            nn.Linear(hidden, 1),
        )
        self.log_std = nn.Parameter(torch.full((act_dim,), -0.6))

    def act(self, obs: torch.Tensor):
        mean = self.actor(obs)
        std = self.log_std.exp().clamp(0.05, 1.0)
        dist = torch.distributions.Normal(mean, std)
        action = dist.sample()
        return action, dist.log_prob(action).sum(-1), self.critic(obs).squeeze(-1)


def export_actor_to_json(model: ActorCritic, metadata: Dict[str, Any]) -> Dict[str, Any]:
    layers: List[Dict[str, Any]] = []
    linears = [m for m in model.actor if isinstance(m, nn.Linear)]
    for idx, lin in enumerate(linears):
        layers.append(
            {
                "weight": [[round(float(v), 5) for v in row] for row in lin.weight.detach().cpu().tolist()],
                "bias": [round(float(v), 5) for v in lin.bias.detach().cpu().tolist()],
                "activation": "tanh" if idx < len(linears) - 1 else "linear",
            }
        )
    policy = {
        "schema_version": 1,
        "robot_model": "puppypi_8dof",
        "skill_id": metadata.get("skill_id", "rl_stable_trot"),
        "task": metadata.get("task", "trot"),
        "control_hz": 25.0,
        "action_scale": float(metadata.get("action_scale", 0.35)),
        "nominal_joints": DEFAULT_STANDING_JOINTS,
        "safety_limits": {
            "joint_min": HARD_JOINT_MIN,
            "joint_max": HARD_JOINT_MAX,
            "max_delta_per_step": HARD_MAX_DELTA,
        },
        "layers": layers,
    }
    return validate_policy_json(policy)


def evaluate_and_render(policy_data: Dict[str, Any], gif_path: Path | None = None, steps: int = 160, task: str = "trot") -> Dict[str, Any]:
    runner = PolicyRunner(policy_data)
    env = PuppyPiTrotEnv(render_mode="rgb_array" if gif_path else None, max_steps=steps, task=task)
    obs, _ = env.reset(seed=7)
    runner.reset()
    frames = []
    total_reward = 0.0
    max_x = 0.0
    max_h = 0.0
    max_air_cm = 0.0
    airborne_frames = 0
    survived = 0
    for _ in range(steps):
        if gif_path is not None and survived % 2 == 0:
            frame = env.render()
            if frame is not None:
                frames.append(frame)
        raw_act = np.tanh(np.asarray(runner.raw_action(obs.tolist()), dtype=np.float32))
        obs, r, term, trunc, info = env.step(raw_act)
        total_reward += r
        max_x = max(max_x, float(info["x"]))
        max_h = max(max_h, float(info["height"]))
        air_cm = float(info.get("min_foot_clear_cm", 0.0))
        max_air_cm = max(max_air_cm, air_cm)
        if air_cm >= 1.5:
            airborne_frames += 1
        survived += 1
        if term or trunc:
            break
    env.close()
    if gif_path is not None and frames:
        gif_path.parent.mkdir(parents=True, exist_ok=True)
        imageio.mimsave(str(gif_path), frames, fps=15, loop=0)
    return {
        "eval_reward": round(total_reward, 2),
        "distance_m": round(max_x, 3),
        "peak_height_m": round(max_h, 3),
        "max_air_cm": round(max_air_cm, 2),
        "airborne_frames": airborne_frames,
        "survived_steps": survived,
    }


def _annotate_frame(frame: np.ndarray, title: str, step_num: int, total_steps: int, reward: float, dist: float, history: List[float]) -> np.ndarray:
    """Draw a clean dark telemetry HUD + mini reward sparkline onto a MuJoCo RGB frame."""
    import cv2

    h, w = frame.shape[:2]
    hud_h = 66
    canvas = np.zeros((h + hud_h, w, 3), dtype=np.uint8)
    canvas[:hud_h] = (15, 23, 42)
    canvas[hud_h:] = frame

    pct = min(100, int(step_num * 100 / max(1, total_steps)))
    cv2.putText(canvas, title, (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (56, 189, 248), 1, cv2.LINE_AA)
    cv2.putText(canvas, f"Step {step_num:,}/{total_steps:,} ({pct}%)", (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (226, 232, 240), 1, cv2.LINE_AA)
    cv2.putText(canvas, f"Reward: {reward:.1f}   Dist: {dist:.2f}m", (10, 57), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (52, 211, 153), 1, cv2.LINE_AA)

    # Mini reward curve sparkline on the right side of the HUD
    gx0, gy0, gw, gh = w - 108, 10, 98, 46
    cv2.rectangle(canvas, (gx0, gy0), (gx0 + gw, gy0 + gh), (30, 41, 59), -1)
    cv2.rectangle(canvas, (gx0, gy0), (gx0 + gw, gy0 + gh), (71, 85, 105), 1)
    if len(history) >= 2:
        lo, hi = min(history), max(history)
        span = max(1e-3, hi - lo)
        pts = []
        for idx, val in enumerate(history):
            px = gx0 + 4 + int((gw - 8) * idx / (len(history) - 1))
            py = gy0 + gh - 4 - int((gh - 8) * (val - lo) / span)
            pts.append((px, py))
        for p1, p2 in zip(pts, pts[1:]):
            cv2.line(canvas, p1, p2, (52, 211, 153), 2, cv2.LINE_AA)
    return canvas


def _capture_stage_frames(policy_data: Dict[str, Any], task: str, title: str, step_num: int, total_steps: int, history: List[float], steps: int = 80) -> List[np.ndarray]:
    runner = PolicyRunner(policy_data)
    env = PuppyPiTrotEnv(render_mode="rgb_array", max_steps=steps, task=task)
    obs, _ = env.reset(seed=7)
    runner.reset()
    frames: List[np.ndarray] = []
    cum_r = 0.0
    for i in range(steps):
        raw_act = np.tanh(np.asarray(runner.raw_action(obs.tolist()), dtype=np.float32))
        obs, r, term, trunc, info = env.step(raw_act)
        cum_r += r
        if i % 2 == 0:
            raw = env.render()
            if raw is not None:
                frames.append(_annotate_frame(raw, title, step_num, total_steps, cum_r, float(info["x"]), history))
        if term or trunc:
            break
    env.close()
    return frames


def train_stable_trot(
    total_steps: int = 50_000,
    rollout_steps: int = 1024,
    out_dir: Path | str = "sim2real/outputs/rl_stable_trot",
    seed: int = 42,
    task: str = "trot",
    domain_randomize: bool = False,
    weak_leg: str | None = None,
    evolution_gif: bool = False,
    max_seconds: float = 0.0,
    target_air_cm: float = 0.0,
    target_dist_m: float = 0.0,
    target_reward: float = 0.0,
) -> Dict[str, Any]:
    torch.manual_seed(seed)
    np.random.seed(seed)
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    skill_id = {
        "dash_jump": "rl_dash_jump",
        "push_recovery": "rl_push_recovery",
        "corgi_trot": "rl_corgi_trot",
        "cat_prowl": "rl_cat_prowl",
        "husky_bound": "rl_husky_bound",
    }.get(task, "rl_stable_trot")
    action_scale = {
        "dash_jump": 0.70,
        "husky_bound": 0.56,
        "push_recovery": 0.50,
        "corgi_trot": 0.42,
        "cat_prowl": 0.36,
    }.get(task, 0.45)
    meta = {"skill_id": skill_id, "task": task, "action_scale": action_scale}

    device = torch.device("cpu")
    env = PuppyPiTrotEnv(max_steps=250, task=task, domain_randomize=domain_randomize, weak_leg=weak_leg)
    model = ActorCritic(obs_dim=20, act_dim=8, hidden=48).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=3e-3)

    t0 = time.time()
    init_policy = export_actor_to_json(model, meta)
    baseline = evaluate_and_render(init_policy, task=task)

    obs, _ = env.reset(seed=seed)
    steps_done = 0
    best_eval_reward = baseline["eval_reward"]
    best_policy = init_policy
    reward_history = [baseline["eval_reward"]]
    evo_frames: List[np.ndarray] = []
    milestones = [int(total_steps * f) for f in (0.25, 0.60)]
    captured_milestones = set()
    if evolution_gif:
        evo_frames.extend(_capture_stage_frames(init_policy, task, f"{skill_id} | Stage 1/4: Newborn", 0, total_steps, list(reward_history)))

    log_file = out_path / "training_log.jsonl"
    log_file.write_text("", encoding="utf-8")
    stopped_reason = "steps_completed"

    while steps_done < total_steps:
        if max_seconds > 0 and (time.time() - t0) >= max_seconds:
            stopped_reason = f"time_limit_{int(max_seconds)}s"
            break
        obs_buf, act_buf, logp_buf, rew_buf, done_buf, val_buf = [], [], [], [], [], []
        for _ in range(rollout_steps):
            o_t = torch.tensor(obs, dtype=torch.float32, device=device)
            with torch.no_grad():
                a_t, lp_t, v_t = model.act(o_t)
            next_obs, rew, term, trunc, _ = env.step(a_t.cpu().numpy())
            done = term or trunc
            obs_buf.append(obs)
            act_buf.append(a_t.cpu().numpy())
            logp_buf.append(float(lp_t.item()))
            rew_buf.append(rew)
            done_buf.append(float(done))
            val_buf.append(float(v_t.item()))
            obs = next_obs
            steps_done += 1
            if done:
                obs, _ = env.reset()

        # GAE(lambda)
        with torch.no_grad():
            next_val = float(model.critic(torch.tensor(obs, dtype=torch.float32, device=device)).item())
        adv = np.zeros(rollout_steps, dtype=np.float32)
        gae = 0.0
        for t in reversed(range(rollout_steps)):
            nv = next_val if t == rollout_steps - 1 else val_buf[t + 1]
            delta = rew_buf[t] + 0.99 * nv * (1.0 - done_buf[t]) - val_buf[t]
            gae = delta + 0.99 * 0.95 * (1.0 - done_buf[t]) * gae
            adv[t] = gae
        ret = adv + np.asarray(val_buf, dtype=np.float32)
        adv = (adv - adv.mean()) / (adv.std() + 1e-8)

        obs_t = torch.tensor(np.asarray(obs_buf), dtype=torch.float32, device=device)
        act_t = torch.tensor(np.asarray(act_buf), dtype=torch.float32, device=device)
        old_lp_t = torch.tensor(np.asarray(logp_buf), dtype=torch.float32, device=device)
        adv_t = torch.tensor(adv, dtype=torch.float32, device=device)
        ret_t = torch.tensor(ret, dtype=torch.float32, device=device)

        idx_all = np.arange(rollout_steps)
        for _ in range(6):
            np.random.shuffle(idx_all)
            for s in range(0, rollout_steps, 128):
                mb = idx_all[s : s + 128]
                mean = model.actor(obs_t[mb])
                std = model.log_std.exp().clamp(0.05, 1.0)
                dist = torch.distributions.Normal(mean, std)
                new_lp = dist.log_prob(act_t[mb]).sum(-1)
                ratio = (new_lp - old_lp_t[mb]).exp()
                surr1 = ratio * adv_t[mb]
                surr2 = torch.clamp(ratio, 0.8, 1.2) * adv_t[mb]
                v_pred = model.critic(obs_t[mb]).squeeze(-1)
                loss = -torch.min(surr1, surr2).mean() + 0.5 * ((v_pred - ret_t[mb]) ** 2).mean() - 0.005 * dist.entropy().sum(-1).mean()
                optimizer.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), 0.5)
                optimizer.step()

        cur_policy = export_actor_to_json(model, meta)
        ev = evaluate_and_render(cur_policy, steps=160, task=task)
        reward_history.append(ev["eval_reward"])
        is_best = ev["eval_reward"] > best_eval_reward
        if is_best:
            best_eval_reward = ev["eval_reward"]
            best_policy = cur_policy
        with log_file.open("a", encoding="utf-8") as lf:
            lf.write(json.dumps({"steps": steps_done, "elapsed_s": round(time.time() - t0, 2), **ev, "is_best": is_best}) + "\n")
        if evolution_gif:
            for idx_m, m_step in enumerate(milestones, start=2):
                if m_step not in captured_milestones and steps_done >= m_step:
                    captured_milestones.add(m_step)
                    label = "Learning..." if idx_m == 2 else "Getting Strong!"
                    evo_frames.extend(_capture_stage_frames(best_policy, task, f"{skill_id} | Stage {idx_m}/4: {label}", steps_done, total_steps, list(reward_history)))
        pct = min(100, int(steps_done * 100 / max(1, total_steps)))
        bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
        star = " ★ NEW BEST" if is_best else ""
        if steps_done % (rollout_steps * 4) == 0 or is_best or steps_done >= total_steps:
            print(
                f"[{skill_id}] {bar} {pct:3d}% ({steps_done:,}/{total_steps:,}) | "
                f"{time.time()-t0:5.1f}s | rew={ev['eval_reward']:6.1f} | "
                f"dist={ev['distance_m']:.2f}m | h={ev['peak_height_m']:.3f}m | "
                f"air={ev['max_air_cm']:.1f}cm ({ev['airborne_frames']}f) | "
                f"steps={ev['survived_steps']}/160{star}",
                flush=True,
            )
        if target_air_cm > 0 and ev["max_air_cm"] >= target_air_cm and ev["airborne_frames"] >= 6 and ev["survived_steps"] >= 140:
            best_policy = cur_policy
            stopped_reason = f"learned_jump_air_{ev['max_air_cm']}cm"
            print(f"🎉 EARLY STOP: PuppyPi learned a real jump! air={ev['max_air_cm']}cm ({ev['airborne_frames']} airborne frames) in {time.time()-t0:.1f}s ({steps_done:,} steps)!", flush=True)
            break
        if target_dist_m > 0 and ev["distance_m"] >= target_dist_m and ev["survived_steps"] >= 155:
            best_policy = cur_policy
            stopped_reason = f"learned_trot_dist_{ev['distance_m']}m"
            print(f"🎉 EARLY STOP: PuppyPi learned a real trot! dist={ev['distance_m']}m in {time.time()-t0:.1f}s ({steps_done:,} steps)!", flush=True)
            break
        if target_reward > 0 and ev["eval_reward"] >= target_reward and ev["survived_steps"] >= 158:
            best_policy = cur_policy
            stopped_reason = f"learned_reward_{ev['eval_reward']}"
            print(f"🎉 EARLY STOP: PuppyPi reached target reward {ev['eval_reward']} in {time.time()-t0:.1f}s ({steps_done:,} steps)!", flush=True)
            break

    elapsed = round(time.time() - t0, 1)
    env.close()

    policy_file = out_path / "policy.json"
    policy_file.write_text(json.dumps(best_policy, indent=2), encoding="utf-8")
    gif_file = out_path / "preview.gif"
    final_eval = evaluate_and_render(best_policy, gif_path=gif_file, steps=160, task=task)
    evo_file = None
    if evolution_gif:
        evo_frames.extend(_capture_stage_frames(best_policy, task, f"{skill_id} | Stage 4/4: Trained!", steps_done, total_steps, list(reward_history), steps=100))
        evo_file = out_path / "evolution.gif"
        imageio.mimsave(str(evo_file), evo_frames, fps=16, loop=0)

    machine = f"{platform.system()} {platform.machine()} ({os.cpu_count()} CPU threads)"
    card = f"""# Training Card: `{skill_id}` (OpenPawPi Motion Policy Pack)

## Overview
- **Task**: `{task}` locomotion for 8-DOF PuppyPi (`puppypi_8dof`)
- **Algorithm**: Proximal Policy Optimization (PPO, 2x48 Tanh MLP, `{policy_file.stat().st_size}` bytes exported JSON)
- **Control Rate**: `25 Hz` (pure-Python/NumPy inference, `< 1 ms/step` on Raspberry Pi 5 CPU — **no PyTorch or GPU needed on the robot**)

## Reference Benchmark
- **Training Machine**: `{machine}`
- **Timesteps**: `{steps_done:,}`
- **Wall-Clock Time**: `{elapsed}s`
- **Before Training**: reward `{baseline['eval_reward']}`, distance `{baseline['distance_m']} m`, peak height `{baseline['peak_height_m']} m`, survived `{baseline['survived_steps']}` steps
- **After Training**: reward `{final_eval['eval_reward']}`, distance `{final_eval['distance_m']} m`, peak height `{final_eval['peak_height_m']} m`, survived `{final_eval['survived_steps']}` steps

## Hardware Requirements
| Mode | Minimum Hardware | Recommended Hardware | Typical Time |
|---|---|---|---|
| **Run on Robot** | Raspberry Pi 5 (CPU only, no GPU) | Raspberry Pi 5 | Real-time 25–50 Hz |
| **Train Locally** | Any 4-core Mac / Windows / Linux laptop, 8 GB RAM | Apple Silicon (M1–M4, 16 GB+) or RTX 3060+ | 15s–3 min |
| **Cloud Training** | Google Colab (Free CPU/T4) | Colab Pro | 1–3 min |

## Safety Limits Enforced by `PolicyRunner`
- **Joint Angle Clamp**: `[{HARD_JOINT_MIN}, {HARD_JOINT_MAX}] rad`
- **Max Slew Rate**: `{HARD_MAX_DELTA} rad/step`
- **Emergency Abort**: Instant neutral stance recovery whenever `SafetyGuard` triggers.
"""
    (out_path / "training_card.md").write_text(card, encoding="utf-8")
    summary = {
        "skill_id": skill_id,
        "stopped_reason": stopped_reason,
        "steps_done": steps_done,
        "policy_path": str(policy_file),
        "policy_bytes": policy_file.stat().st_size,
        "gif_path": str(gif_file),
        "log_path": str(log_file),
        "elapsed_s": elapsed,
        "baseline": baseline,
        "final": final_eval,
    }
    print(json.dumps(summary, indent=2))
    return summary


def main():
    parser = argparse.ArgumentParser(description="Train OpenPawPi 8-DOF Motion Policy Packs")
    parser.add_argument("--task", choices=["trot", "dash_jump", "push_recovery", "corgi_trot", "cat_prowl", "husky_bound"], default="trot", help="Motion task to train")
    parser.add_argument("--steps", type=int, default=40_000, help="Total PPO environment timesteps")
    parser.add_argument("--out", default=None, help="Output directory")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--randomize", action="store_true", help="Enable Domain Randomization for imperfect/worn hardware")
    parser.add_argument("--weak-leg", choices=["lf", "rf", "lb", "rb"], default=None, help="Train adaptation for an injured/weak leg")
    parser.add_argument("--evolution-gif", action="store_true", help="Record a 4-stage HUD evolution timelapse GIF (evolution.gif)")
    parser.add_argument("--max-seconds", type=float, default=0.0, help="Hard wall-clock time budget in seconds (0 = unlimited)")
    parser.add_argument("--target-air-cm", type=float, default=0.0, help="Early-stop once all 4 feet clear ground by >= N cm")
    parser.add_argument("--target-dist-m", type=float, default=0.0, help="Early-stop once forward distance >= N meters")
    parser.add_argument("--target-reward", type=float, default=0.0, help="Early-stop once eval reward >= target")
    args = parser.parse_args()
    default_id = {
        "dash_jump": "rl_dash_jump",
        "push_recovery": "rl_push_recovery",
        "corgi_trot": "rl_corgi_trot",
        "cat_prowl": "rl_cat_prowl",
        "husky_bound": "rl_husky_bound",
    }.get(args.task, "rl_stable_trot")
    out_dir = args.out or f"sim2real/outputs/{default_id}"
    train_stable_trot(
        total_steps=args.steps,
        out_dir=out_dir,
        seed=args.seed,
        task=args.task,
        domain_randomize=args.randomize,
        weak_leg=args.weak_leg,
        evolution_gif=args.evolution_gif,
        max_seconds=args.max_seconds,
        target_air_cm=args.target_air_cm,
        target_dist_m=args.target_dist_m,
        target_reward=args.target_reward,
    )


if __name__ == "__main__":
    main()
