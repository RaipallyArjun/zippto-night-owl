# Answer table

## Q1: Delivered orders after cleaning (all 16 weeks)

```sql
SELECT count(*) AS delivered_orders FROM orders;
```

```
 delivered_orders
           316981
```

## Q2: Net GMV by city since launch, ranked (refunds attributed to the original order)

```sql
SELECT city, round(sum(gmv-refund),2) AS net_gmv FROM orders WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
```

```
     city     net_gmv
Bengaluru 32123771.74
   Mumbai 29164027.49
 Gurugram 17017372.66
Hyderabad 16815852.52
```

## Q3: Night share of orders since launch (%)

```sql
SELECT round(100*avg(night::INT),2) AS night_share_pct FROM orders WHERE since_launch;
```

```
 night_share_pct
           16.89
```

## Q4: AOV (GMV), night vs day, since launch

```sql
SELECT if(night,'night','day') AS period, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

```
period    aov
 night 475.08
   day 575.30
```

## Q5: On-time %, night vs day, since launch

```sql
SELECT if(night,'night','day') AS period, round(100*avg(on_time::INT),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

```
period  on_time_pct
 night        80.31
   day        66.58
```

## Q6: Contribution margin per order, night vs day, since launch (includes empty store-nights)

```sql
SELECT if(o.night,'night','day') AS period,
  round((sum(net_revenue-rider_cost-packaging)
         - if(o.night,(SELECT sum(cost) FROM store_nights),0)) / count(*), 2) AS cm_per_order
FROM orders o WHERE since_launch GROUP BY o.night ORDER BY o.night DESC;
```

```
period  cm_per_order
 night        -21.52
   day         97.17
```

## Q7: Night contribution margin per night order by city, most negative first

```sql
SELECT city, round(sum(cm)/count(*),2) AS cm_per_night_order FROM econ WHERE night AND since_launch GROUP BY city ORDER BY 2;
```

```
     city  cm_per_night_order
Hyderabad              -52.14
 Gurugram              -50.65
   Mumbai               -9.41
Bengaluru               -1.77
```

## Q8: Night repeat rate

```sql
SELECT round(100*avg((n>=2)::INT),2) AS night_repeat_pct, count(*) AS night_customers
FROM (SELECT customer_id, count(*) n FROM orders WHERE night AND since_launch GROUP BY 1);
```

```
 night_repeat_pct  night_customers
            85.72             8968
```

## Q9: Refunded GMV as % of GMV, night vs day, since launch

```sql
SELECT if(night,'night','day') AS period, round(100*sum(refund)/sum(gmv),3) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
```

```
period  refund_rate_pct
 night            2.719
   day            1.810
```

## Q10: Duplicate order rows removed

```sql
SELECT (SELECT count(*) FROM std) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
```

```
 duplicate_rows_removed
                   3702
```

## Q11: Raw rows stamped in UTC

```sql
SELECT count(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
```

```
 utc_rows
   102224
```

## Q12: Night orders per assigned user since launch, by group, and % lift

```sql
WITH g AS (
  SELECT a.experiment_group, count(o.order_id)*1.0 / count(DISTINCT a.customer_id) AS per_user
  FROM assignment a LEFT JOIN orders o ON o.customer_id=a.customer_id AND o.night AND o.since_launch
  GROUP BY 1)
SELECT round(f.per_user,4) AS free_delivery, round(c.per_user,4) AS control,
  round(100*(f.per_user/c.per_user-1),2) AS lift_pct
FROM g f, g c WHERE f.experiment_group='free_delivery' AND c.experiment_group='control';
```

```
 free_delivery  control  lift_pct
        0.7467   0.6501     14.85
```
