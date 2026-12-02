# H2 hierarchical dynamic logit: amendment v2 (sampler only), pre-registered

Written after the v1 validation failed (`STATUS_v1.json`) and **before any v2 code or output exists**. v1 stays
reported as a failed validation; v2 does not replace it.

## What is unchanged (locked)
Likelihood, design matrix, CRE terms, exclusions, priors (α ~ N(0, 2.5²), γ ~ N(0, 1), others N(0, 1),
τ ~ HalfNormal(1)), sensitivities, estimands (γ, existing-dossier APE, population APE), scenarios i–vi,
data-generating values, event-rate calibration, replicate seeds, 100 replicates per scenario per domain, and
**all pass criteria**: for registry i–iv, coverage ≥ 0.90, |mean bias of γ| < 2 × its simulation SE, and
wrong-sign/false exclusion of zero ≤ 5%. The convergence gate is unchanged: R-hat ≤ 1.01 and bulk ESS ≥ 400 for
α, γ, τ and both APEs.

## What changes (computation only)
Transition kernel v2, one sweep:
1. ω ~ PG(1, ψ) (unchanged).
2. **(β, a) jointly** from their exact Gaussian full conditional given ω, τ (β drawn from its marginal with a
   integrated out by a Schur complement, then a | β).
3. **Centred τ update:** τ | a. With u = τ², u ~ GIG(λ = −(N−1)/2, χ = Σ a_n², ψ = 1/s²) under HalfNormal(s).
4. **Non-centred τ update:** η = a/τ; τ | η, ω, β from the exact truncated normal (the v1 step); a = τη.
Steps 3 and 4 together are an ancillarity–sufficiency interweave. Each step leaves the posterior invariant.
**Chain schedule for every validation fit: 4 × (1000 warm-up + 1000 draws)**, as originally pre-registered.

## Kernel checks (must pass before the full validation is run)
* GIG step: draws match the numerically normalised conditional density of τ | a (KS p > 0.01 at three settings).
* Independent reference: on small simulated panels, including τ = 0 and near-zero generating values, v2 posterior
  means and SDs of γ, τ and α agree with an independent sampler. The reference marginalises a_n by
  Gauss–Hermite quadrature and runs random-walk Metropolis on (β, log τ), sharing no code with the PG Gibbs
  sampler. The tolerance is 4 × the combined Monte Carlo SE.
* SBC repeated for the v2 kernel (200 replicates, L = 99, γ, τ, existing-dossier APE).
* Mixing diagnostics at several chain lengths (reported only; not a gate).

## Decision rule
Real data are analysed **only if** v2 passes every locked validation criterion above. Otherwise H2-hierarchical
is reported as failed validation for v1 and v2, and no real-data estimate is produced. Any change to the
model or priors would be a separate amendment v3 with a complete re-validation.
