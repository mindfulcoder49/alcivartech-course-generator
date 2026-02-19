# Cost Breakdown

## Fly.io Machine Pricing (as of 2025)

| Machine Type | vCPU | RAM | $/hour | $/month (24/7) |
|---|---|---|---|---|
| shared-cpu-1x | 1 shared | 256 MB | $0.0044 | $3.19 |
| shared-cpu-2x | 2 shared | 512 MB | $0.0085 | $6.10 |
| shared-cpu-4x | 4 shared | 1 GB | $0.0170 | $12.20 |
| shared-cpu-8x | 8 shared | 2 GB | $0.0340 | $24.40 |
| performance-1x | 1 dedicated | 2 GB | $0.0402 | $29.00 |
| performance-2x | 2 dedicated | 4 GB | $0.0804 | $58.00 |

**Volumes:** $0.15/GB/month (SSD persistent storage)
**Bandwidth:** First 100 GB outbound free, then $0.02/GB

> Fly.io auto-stop reduces costs dramatically for low-traffic apps.
> With auto-stop enabled, a machine only charges when running.

---

## Scenario A: Single Machine (Low Cost)

**Config:** `fly-single.toml` — one shared-cpu-1x serving FastAPI + static frontend

| Component | Config | Monthly |
|---|---|---|
| Machine (shared-cpu-1x) | 1 GB RAM option, auto-stop | $3.19–$6.10 |
| Persistent Volume | 1 GB SSD (SQLite data) | $0.15 |
| Bandwidth | <10 GB/month (free tier) | $0.00 |
| **Total Infrastructure** | | **~$3.34–$6.25/mo** |

**Best for:** Personal projects, demos, low-traffic deployments

---

## Scenario B: Scalable Deployment

**Config:** `fly.toml` (backend) + `fly-frontend.toml` (frontend)

| Component | Config | Monthly |
|---|---|---|
| Backend (shared-cpu-2x) | 1 GB RAM, min 1 machine | $6.10 |
| Frontend nginx (shared-cpu-1x) | auto-stop | $3.19 |
| Persistent Volume | 3 GB SSD | $0.45 |
| Bandwidth | 10–50 GB/month | $0.00–$0.20 |
| **Total Infrastructure** | | **~$9.74–$12/mo** |

**Best for:** Production use, multiple users, needs reliable uptime

---

## LLM Costs: OpenAI API

| Model | Input ($/M tokens) | Output ($/M tokens) | Context Window |
|---|---|---|---|
| gpt-4o-mini | $0.15 | $0.60 | 128K |
| **gpt-4o** (used) | **$2.50** | **$10.00** | **128K** |
| gpt-4.1 | $2.00 | $8.00 | 1M |

### Per-Generation Cost (gpt-4o)

A typical course generation with 1-2 judge iterations uses approximately:

| Phase | Input Tokens | Output Tokens | Cost |
|---|---|---|---|
| Researcher (iteration 1) | ~5,000 | ~3,000 | ~$0.060 |
| Judge (iteration 1) | ~4,000 | ~200 | ~$0.015 |
| Researcher (iteration 2, if needed) | ~6,000 | ~3,500 | ~$0.071 |
| Judge (iteration 2) | ~5,000 | ~200 | ~$0.018 |
| Content Builder | ~8,000 | ~5,000 | ~$0.099 |
| **Total (2 iterations)** | ~28,000 | ~11,900 | **~$0.263** |
| **Total (1 iteration)** | ~17,000 | ~8,200 | **~$0.174** |

> Actual costs vary by topic complexity and research depth.

---

## Monthly Cost Estimator

| Courses/month | Single Machine | Scalable |
|---|---|---|
| 5 | $3.34 + $0.87 = **$4.21** | $9.74 + $0.87 = **$10.61** |
| 10 | $3.34 + $1.74 = **$5.08** | $9.74 + $1.74 = **$11.48** |
| 25 | $3.34 + $4.35 = **$7.69** | $9.74 + $4.35 = **$14.09** |
| 50 | $3.34 + $8.70 = **$12.04** | $9.74 + $8.70 = **$18.44** |
| 100 | $3.34 + $17.40 = **$20.74** | $9.74 + $17.40 = **$27.14** |
| 250 | $3.34 + $43.50 = **$46.84** | $9.74 + $43.50 = **$53.24** |

*LLM cost assumes $0.174 per course (1 iteration avg)*

---

## Cost Optimization Tips

1. **Use claude-haiku-4-5** for judge/researcher, claude-sonnet-4-6 only for content builder
   - Saves ~60% on LLM costs per generation

2. **Enable auto-stop** on Fly.io machines
   - Idle machines stop automatically, only charge when running

3. **Reduce max iterations** from 3 to 1
   - Set `MAX_RESEARCH_ITERATIONS=1` in env — skips quality loop

4. **Cache research** for similar topics
   - Not implemented but easy to add: hash topic → Redis/DB lookup

5. **Prompt caching** (Anthropic feature)
   - System prompts repeated across requests can be cached at $0.30/M tokens
   - ~80% discount on cached tokens for long system prompts
