---
theme: seriph
title: "Pollux: Co-adaptive Cluster Scheduling for Goodput-Optimized Deep Learning"
info: |
  Example: converting an academic paper (Pollux, OSDI'21) into a slide deck
class: text-center
drawings:
  persist: false
transition: slide-left
mdc: true
---

# Pollux

## Co-adaptive Cluster Scheduling for Goodput-Optimized Deep Learning

<div class="pt-4 text-gray-400">
Qiao et al. — OSDI 2021
</div>

<div class="abs-br m-6 text-sm text-gray-500">
  Example paper-to-slides conversion
</div>

<!--
This is a demo of converting an academic paper into slides using slidev-maker.
Pollux (OSDI'21) is a cluster scheduler for DL training that co-adapts resource allocations with job training parameters.
-->

---
layout: section
---

# Problem

Why existing DL cluster schedulers leave performance on the table

---

# The Scheduling Gap

<div class="grid grid-cols-2 gap-8">
<div>

### Static Resource Allocation

Current schedulers (YARN, K8s, Tiresias) assign **fixed resources** at job submission time:

```yaml
resources:
  gpus: 4
  batch_size: 64
```

Users must guess optimal configuration **before training starts**

</div>
<div>

### What Goes Wrong

- **Under-provisioned**: Job too slow, wastes time
- **Over-provisioned**: Wasted GPUs sitting idle
- **Wrong batch size**: Throughput suffers
- **No adaptation**: Can't respond to cluster state changes

</div>
</div>

<div class="mt-6 border-l-4 border-red-500 pl-4">

**Key insight:** Optimal resources depend on training progress, which isn't known at submission time

</div>

<!--
The core problem: users submit DL training jobs with fixed resource requests, but the optimal allocation depends on training dynamics that only become apparent during training. Batch size, learning rate, and GPU count are all interdependent.
-->

---

# Goodput: The Right Metric

<div class="grid grid-cols-2 gap-8 mt-4">
<div>

### Throughput vs Goodput

**Throughput** = samples processed per second

**Goodput** = *useful* samples per second (accounting for statistical efficiency)

Doubling batch size may double throughput but **halve statistical efficiency** — net goodput unchanged

</div>
<div>

### The Trade-off

```mermaid {scale: 0.7, theme: 'neutral'}
graph TB
    A["More GPUs"] --> B["Larger batch possible"]
    B --> C["Higher throughput"]
    B --> D["Lower stat. efficiency"]
    C --> E["Goodput = throughput × efficiency"]
    D --> E
```

</div>
</div>

<!--
Goodput is the key metric. It captures the fact that larger batches process more samples per second but each sample contributes less to model convergence. The optimal batch size balances these two effects and changes over training.
-->

---
layout: section
---

# Approach

Co-adaptive scheduling: jointly optimize allocation and training parameters

---

# Pollux Architecture

<div class="grid grid-cols-2 gap-6">
<div>

### Two-Level Optimization

1. **Cluster level** — Pollux scheduler allocates GPUs across jobs to maximize total goodput

2. **Job level** — PolluxAgent inside each job adapts batch size and learning rate to current allocation

### Key Idea

Neither level optimizes alone. The scheduler knows what allocations are possible; the agent knows what's efficient for this job.

</div>
<div>

### Scheduling Loop

```mermaid {scale: 0.6, theme: 'neutral'}
flowchart TB
    A["Measure training\nmetrics"] --> B["Fit goodput\nfunction"]
    B --> C["Scheduler: optimize\nGPU allocations"]
    C --> D["Agent: adapt\nbatch size + LR"]
    D --> A
```

Continuous feedback loop — no static configuration needed

</div>
</div>

<!--
Pollux introduces a co-adaptive loop: the scheduler allocates GPUs based on goodput predictions, and each job's agent adapts its training hyperparameters to the allocation it receives. This creates a feedback loop that converges to near-optimal configurations.
-->

---

# Results

<div class="mt-4 text-sm">

| Metric | Tiresias | Optimus | **Pollux** | **Improvement** |
|--------|----------|---------|------------|-----------------|
| Avg JCT | 1.00x | 0.78x | **0.54x** | **46% faster** |
| Makespan | 1.00x | 0.91x | **0.73x** | **27% shorter** |
| GPU util. | 58% | 64% | **83%** | **+25 points** |

</div>

<div class="mt-6 grid grid-cols-2 gap-6">

<div class="border rounded-lg p-4 bg-green-50">

### Why It Works

- Adapts batch size as training progresses
- Gives more GPUs to jobs that benefit most
- Reduces GPU idle time via elastic scaling

</div>

<div class="border rounded-lg p-4 bg-blue-50">

### Limitations

- Requires DL-specific goodput model
- Not general to non-DL workloads
- Intrusive: modifies training loop

</div>

</div>

<!--
The results are strong: 46% faster average job completion time vs Tiresias, 83% GPU utilization. But note the limitations — Pollux is DL-specific and requires modifying the training loop, which limits its applicability to other workload types.
-->

---

# Key Takeaways

<div class="mt-8 space-y-6">

### 1. Co-adaptation beats static allocation
Jobs and scheduler should communicate, not operate in isolation

### 2. Goodput > throughput
The right metric captures both system efficiency and statistical efficiency

### 3. Elasticity needs workload awareness
Blindly adding GPUs can hurt — the scheduler must understand how each job scales

</div>

<div class="mt-8 text-center text-gray-500 text-sm">

Qiao et al. "Pollux: Co-adaptive Cluster Scheduling for Goodput-Optimized Deep Learning." OSDI 2021.

</div>

<!--
Three takeaways for the audience. The co-adaptation idea is powerful but Pollux's limitation is that it's DL-specific. A natural question: can we generalize this to arbitrary workloads?
-->
