# Compare a goals lesson with a block lesson

AI Test Children can run a ready goals course and a ready block course. After both runs finish, read cost and speed from the stored chats. No extra model call is made.

1. Start one run on the goals course and one run on the block course of the same content. Use the same test children, tutor model, and child model.
2. Wait until both runs are finished or stopped.
3. Read `GET /kc/harness/compare?goals_run_id=<goals>&block_run_id=<blocks>`.

The reply includes, for each run:

- lessons finished
- median turns to finish
- cost per finished lesson
- median tutor-call duration in milliseconds
- for a goals run: finish depth, outcomes, key items, share of outcomes shown independently, lenient-suspect count, rejected claims, disputes, questions asked, stalled share, and stored quick checks

`cost_ratio` is goals cost divided by block cost. `speed_delta_ms` is goals median turn time minus block median turn time.

A live model key is required to produce those numbers. Without a key the runner cannot open a tutor turn.

This comparison recommends nothing about `main`.
