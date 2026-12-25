# Night Owl analysis walkthrough

Use the [executed notebook](Night-Owl.ipynb) to reproduce these numbers and the [report](output/pdf/night-owl.pdf) for the decision.

## 1. Reconcile order identity

An order at 18:30 UTC on 27 September lands at midnight on the launch date in India. At 22:30 UTC it lands at 04:00 IST and counts as day. The notebook checks both boundaries. The original export has 102,224 UTC rows. Local conversion changes 17,710 raw day or night labels.

Store city and local time resolve differences that hide duplicates. Only 1,133 copies match in every raw field. The normalized event IDs remove 3,702 copies. A build assertion rejects conflicting events. Refund IDs end in -R. Strip that suffix after deduplication, match the delivery, and subtract the credit once from net GMV.

## 2. Trace the margin

Run this after [clean.sql](sql/clean.sql) in the same DuckDB connection.

```sql
SELECT count(*) AS store_nights, countif(volume=0) AS empty_nights,
       sum(fixed) AS billed, sum(volume) AS orders
FROM nights;
SELECT band, sum(cm) AS contribution, sum(cm)/sum(orders) AS cm_per_order
FROM ledger GROUP BY band;
```

At night, ₹113.71 of net revenue pays for a ₹58 rider and ₹7 packaging. The remaining ₹48.71 cannot cover the ₹70.23 average allocation. The ledger charges 16 stores for 56 nights each. Empty nights count toward cost and contribute zero to volume.

## 3. Challenge the experiment

The night order count divided by buyers rises 12.97%. That conditions on a decision made after assignment. Dividing by everyone assigned gives 14.85% lift. [Question 12](sql/answers.sql) keeps non-buyers in the denominator by placing the night filter inside the left join.

Across all assignments, the waiver raised the share of repeat buyers by 1.34 percentage points. The late activity gap was only 0.18 points and its interval includes zero. There are no observations after withdrawal of the offer. The experiment identifies the effect of the fee during service, while the effect of opening night delivery remains unknown.

## 4. Test the recommendation

- In Explorer choose Mumbai, Day, W3 and Control. Expect 2,784 deliveries and ₹97.02 contribution per delivery. Drill into SMUM00 by hour and download the table.
- In Break-even select ₹25 for all and four stores in each pilot city. The modeled eight-week network loss is ₹368,029.
- Set two stores and 90% retained demand. The network projects +₹87,868, but both pilot cities have individual intervals spanning zero. Add ₹5 per retained delivery for riders. Network contribution falls to +₹44,956 with an interval from −₹8,266 to +₹98,178.
- In Ask the data try “Which city has the worst night margin?” and follow with “What about day?” The tool uses local matching and shows the scope of each calculation.

Price was randomized. Coverage, demand retention and travel cost are assumptions. Compare two and four stores on randomly assigned city-nights at a fixed price, balancing weekdays. Track rejected demand, service quality and total city-night contribution before expanding.
