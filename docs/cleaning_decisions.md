# Cleaning and modelling decisions

Raw 340,249 rows, then 336,547 after de-duplication, 335,647 after removing tests, and 316,981 delivered orders (the rest are 10,005 refund rows and 8,661 cancelled rows).

## 1. Timestamps: UTC and IST are mixed
- The `legacy_pos` source writes UTC (rows end in `Z`: 102,224 of them); `app` writes IST.
- Fix: add 5h30 to `legacy_pos` rows.
- Why it matters: a midnight window is sensitive to this. Without the fix, 17,710 rows would move between night and day.
- Check: duplicate pairs from the two systems agree to the second after the shift.

## 2. City spellings
- 13 spellings (Bombay, BLR, Gurgaon, trailing spaces, mixed case) mapped to 4 cities; 102,359 rows affected.
- An unmapped spelling would become NULL and `run.py` fails if that happens.

## 3. Duplicates (3,702 rows)
- Key: `order_id` plus `status`. A refund row has its own id, so keying on `order_id` alone would be wrong.
- De-duplicate after fixing time zone and city. 1,133 duplicates are byte-identical; the other 2,569 differ only in city spelling or time zone, so a plain row-level dedupe would miss them.

## 4. Test orders
- Rows from customer `C_TEST_QA` at Rs 1; 917 raw rows, 900 left after de-duplication. Removed.

## 5. Refunds
- Refunds are negative rows with the original id plus `-R`, stamped 6 hours after the order.
- Link by id without the `-R` and attribute the refund to the original order's time and city. Attributing by refund time would push some night refunds into the day.
- Net GMV = GMV minus refunds on delivered orders in the window.

## 6. Cancelled orders
- 8,661 rows after cleaning; excluded because questions are about delivered orders.

## 7. Contribution margin
- Net revenue = 22% x (GMV - discount) + delivery fee, as defined in the cost sheet. Refunds are not deducted in the headline number; the report also gives the version after refunds (night about Rs -34).
- Costs: rider cost by IST hour of the order, Rs 7 packaging, and for night orders the store cost.
- Store cost = Rs 2,300 x 16 night-enabled stores x 56 nights since launch = Rs 20.6 lakh. It is counted in full, so a store-night with no orders would still be charged (none occurred here). It is spread over each city-week's night orders, so any slice by city or week adds up to the true total.

## 8. On-time
- Compared with each order's own promised minutes. The night promise is 15 minutes and the day promise is 10, so night's higher on-time rate is not better service. Within 10 minutes, night is 28% against 67% by day.

## 9. Experiment
- Unit of randomisation is the user; all 42,000 assigned users are in the denominator, including those who never ordered.
- Checks: sample ratio (p=0.34), pre-launch orders (p=0.83), pre-launch GMV (p=0.53), city mix (p=0.49), signup age (p=0.009, adjusted for).
- Rows conditioned on ordering at night (per night user, margin per night order) are descriptive only.
- Novelty: weekly lift and a per-user slope; the last two weeks are not distinguishable from zero.
