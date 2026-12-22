# Fourth-down holdout plan

## Single primary test

The one primary holdout test is the adjusted association between a close fourth-down conversion and later-half net EPA per play, using **2010–2017 regular-season games** and the **±2-yard window**. This is the only holdout specification. The holdout data will be loaded only after this plan and the model are locked.

## Exact sample and treatment

- Include regular-season fourth-down run and pass attempts with nonmissing `yards_gained`, `ydstogo`, `fourth_down_converted`, and `fixed_drive`.
- Define yardage margin as `yards_gained - ydstogo`; the sample includes attempts with `abs(margin) <= 2`.
- Define conversion status from `fourth_down_converted`. Count disagreements between that flag and whether the yardage margin is nonnegative, and retain those rows using the recorded conversion flag.
- Exclude non-run/pass plays and attempts without a valid conversion flag or required yardage fields.
- Each qualifying attempt is one observation. Attempts with no eligible later plays in the same half are omitted from the regression.

## Exact outcome and weights

For each qualifying attempt, take all run/pass plays with valid EPA **after the end of the drive containing the attempt and through the end of that same half**. Express every play's EPA from the attempting team's perspective: keep EPA when the attempting team has the ball, and flip the sign when the opponent has the ball. The outcome is the mean net EPA per play across those later plays.

Use weighted least squares with each attempt's number of eligible later run/pass plays as its weight. Thus the weight is the count of plays contributing to that attempt's net EPA outcome.

## Exact controls and inference

Use only controls measured before the fourth-down attempt snap:

- spread from the attempting offense's perspective;
- home-team indicator;
- `yardline_100`;
- score differential from the attempting offense's perspective;
- game seconds remaining;
- pre-snap `wp`;
- `ydstogo`;
- fourth-down attempt play type (run or pass).

Include attempting-offense team fixed effects (`C(posteam)`) and season fixed effects (`C(season)`). Cluster standard errors by `game_id`.

Report the conversion coefficient in EPA/play, standard error, 95% confidence interval, p-value, number of attempt windows, number of games, total play weight, and minimum detectable effect (`2.8 × SE`).

## Decision rule

Apply this rule to the **95% confidence interval for adjusted net EPA in the ±2-yard window**:

1. If the interval is entirely above zero, report evidence of positive carryover and its estimated size.
2. If the interval includes zero and its upper limit is below **+0.037 EPA/play**, report no meaningful carryover and state that the interval rules out a lift above its upper limit.
3. If the interval includes zero and its upper limit is at or above **+0.037 EPA/play**, report the result as inconclusive.
4. If the interval is entirely below zero, report an unexpected negative effect.

The +0.037 EPA/play threshold corresponds to roughly one expected point over about 27 plays remaining in a half. This practical threshold was chosen before loading the holdout data.

## Holdout discipline

Do not load or inspect 2010–2017 while revising the analysis. Do not use holdout results to alter the sample window, outcome, weights, controls, fixed effects, or decision rule. Run the single primary test once after locking the specification. Exploratory 2018–2025 models are not additional holdout tests.
