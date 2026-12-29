# Evaluation questions: review sheet

For each question, check three things: would a manager ask this, does it have only one sensible answer, and does the SQL answer exactly that? Long answers show the first 5 rows.

## Easy

### q01. How many sales orders are there in total?

```sql
SELECT count(*) FROM sales.salesorderheader
```

**Answer:** 31,465

### q02. How many sales orders were placed online?

```sql
SELECT count(*) FROM sales.salesorderheader WHERE onlineorderflag
```

**Answer:** 27,659

### q03. What is the total amount due across all sales orders, including tax and freight?

```sql
SELECT sum(totaldue) FROM sales.salesorderheader
```

**Answer:** 123,216,786.1159

### q04. How many sales orders were placed in 2024?

```sql
SELECT count(*) FROM sales.salesorderheader
WHERE orderdate >= '2024-01-01' AND orderdate < '2025-01-01'
```

**Answer:** 14,244

### q05. What is the date of the first sales order and the date of the most recent one?

```sql
SELECT min(orderdate)::date, max(orderdate)::date FROM sales.salesorderheader
```

**Answer:** 2022-05-30 | 2025-06-29

### q06. How many products are in the catalogue?

```sql
SELECT count(*) FROM production.product
```

**Answer:** 504

### q07. How many products do we make ourselves rather than buy?

```sql
SELECT count(*) FROM production.product WHERE makeflag
```

**Answer:** 239

### q08. List the names and list prices of the products that cost more than 3,000 at list price.

```sql
SELECT name, listprice FROM production.product WHERE listprice > 3000
```

**Answer** (13 rows):

- Mountain-100 Black, 38 | 3,374.99
- Mountain-100 Black, 42 | 3,374.99
- Mountain-100 Black, 44 | 3,374.99
- Mountain-100 Black, 48 | 3,374.99
- Mountain-100 Silver, 38 | 3,399.99

### q09. How many products are there in each colour? Leave out products with no colour recorded.

```sql
SELECT color, count(*) FROM production.product
WHERE color IS NOT NULL GROUP BY color
```

**Answer** (9 rows):

- Black | 93
- Blue | 26
- Grey | 1
- Multi | 8
- Red | 38

### q10. How many current employees are there?

```sql
SELECT count(*) FROM humanresources.employee WHERE currentflag
```

**Answer:** 290

### q11. How many current employees are women?

```sql
SELECT count(*) FROM humanresources.employee
WHERE currentflag AND gender = 'F'
```

**Answer:** 84

### q12. What are the names of the departments in the Manufacturing group?

```sql
SELECT name FROM humanresources.department WHERE groupname = 'Manufacturing'
```

**Answer** (2 rows):

- Production Control
- Production

### q13. How many active vendors do we have?

```sql
SELECT count(*) FROM purchasing.vendor WHERE activeflag
```

**Answer:** 100

### q14. How many vendors are there for each credit rating?

```sql
SELECT creditrating, count(*) FROM purchasing.vendor GROUP BY creditrating
```

**Answer** (5 rows):

- 1 | 84
- 2 | 9
- 3 | 7
- 4 | 2
- 5 | 2

### q15. What is the largest amount due on a single sales order, including tax and freight?

```sql
SELECT max(totaldue) FROM sales.salesorderheader
```

**Answer:** 187,487.825

### q16. How many units were scrapped across all work orders?

```sql
SELECT sum(scrappedqty) FROM production.workorder
```

**Answer:** 10,651

### q17. What is the average rating in product reviews?

```sql
SELECT avg(rating) FROM production.productreview
```

**Answer:** 4.0

### q18. How many products have stopped being sold, meaning they have a sell end date?

```sql
SELECT count(*) FROM production.product WHERE sellenddate IS NOT NULL
```

**Answer:** 98

### q19. Which sales territories are in Europe?

```sql
SELECT name FROM sales.salesterritory WHERE "group" = 'Europe'
```

**Answer** (3 rows):

- France
- Germany
- United Kingdom

### q20. How many units of stock do we hold across all warehouse locations?

```sql
SELECT sum(quantity) FROM production.productinventory
```

**Answer:** 335,974

## Medium

### q21. How many products are there in each product category?

```sql
SELECT c.name, count(*)
FROM production.product p
JOIN production.productsubcategory s USING (productsubcategoryid)
JOIN production.productcategory c USING (productcategoryid)
GROUP BY c.name
```

**Answer** (4 rows):

- Accessories | 29
- Bikes | 97
- Clothing | 35
- Components | 134

### q22. What is the total revenue for each product category, after discounts and before tax and freight?

```sql
SELECT c.name, sum(d.orderqty * d.unitprice * (1 - d.unitpricediscount)) AS revenue
FROM sales.salesorderdetail d
JOIN production.product p USING (productid)
JOIN production.productsubcategory s USING (productsubcategoryid)
JOIN production.productcategory c USING (productcategoryid)
GROUP BY c.name
```

**Answer** (4 rows):

- Accessories | 1,272,072.8839
- Bikes | 94,651,172.7047
- Clothing | 2,120,542.5248
- Components | 11,802,593.2864

### q23. Which 5 products have sold the most units? Show the product name and units sold.

```sql
SELECT p.name, sum(d.orderqty) AS units
FROM sales.salesorderdetail d
JOIN production.product p USING (productid)
GROUP BY p.productid, p.name
ORDER BY units DESC LIMIT 5
```

**Answer** (5 rows):

- AWC Logo Cap | 8,311
- Water Bottle - 30 oz. | 6,815
- Sport-100 Helmet, Blue | 6,743
- Long-Sleeve Logo Jersey, L | 6,592
- Sport-100 Helmet, Black | 6,532

### q24. Which 10 products bring in the most revenue after discounts, before tax and freight? Show the product name and revenue.

```sql
SELECT p.name, sum(d.orderqty * d.unitprice * (1 - d.unitpricediscount)) AS revenue
FROM sales.salesorderdetail d
JOIN production.product p USING (productid)
GROUP BY p.productid, p.name
ORDER BY revenue DESC LIMIT 10
```

**Answer** (10 rows):

- Mountain-200 Black, 38 | 4,400,592.8004
- Mountain-200 Black, 42 | 4,009,494.7618
- Mountain-200 Silver, 38 | 3,693,678.0253
- Mountain-200 Silver, 42 | 3,438,478.8604
- Mountain-200 Silver, 46 | 3,434,256.9419

### q25. What is the order subtotal by sales territory, from highest to lowest?

```sql
SELECT t.name, sum(h.subtotal) AS subtotal
FROM sales.salesorderheader h
JOIN sales.salesterritory t USING (territoryid)
GROUP BY t.name
ORDER BY subtotal DESC
```

**Answer** (10 rows):

- Southwest | 24,184,609.6011
- Canada | 16,355,770.4553
- Northwest | 16,084,942.5482
- Australia | 10,655,335.9598
- Central | 7,909,009.0062

### q26. For each year, how many sales orders were there and what was their total subtotal?

```sql
SELECT extract(year FROM orderdate)::int AS year, count(*), sum(subtotal)
FROM sales.salesorderheader
GROUP BY year
```

**Answer** (4 rows):

- 2022 | 1,692 | 14,561,051.5915
- 2023 | 3,830 | 31,604,921.9474
- 2024 | 14,244 | 43,671,889.5037
- 2025 | 11,699 | 20,008,518.3613

### q27. Show the total order subtotal for each month of 2024 in date order. Give the month as a number from 1 to 12.

```sql
SELECT extract(month FROM orderdate)::int AS month, sum(subtotal)
FROM sales.salesorderheader
WHERE orderdate >= '2024-01-01' AND orderdate < '2025-01-01'
GROUP BY month ORDER BY month
```

**Answer** (12 rows):

- 1 | 2,087,872.4623
- 2 | 2,343,260.2335
- 3 | 3,407,037.4116
- 4 | 2,533,057.4108
- 5 | 3,258,341.1307

### q28. How much higher is the average order subtotal for orders not placed online than for online orders?

```sql
SELECT avg(subtotal) FILTER (WHERE NOT onlineorderflag)
     - avg(subtotal) FILTER (WHERE onlineorderflag)
FROM sales.salesorderheader
```

**Answer:** 20,086.1327

### q29. Who are the top 5 salespeople by total order subtotal? Show first name, last name and subtotal.

```sql
SELECT p.firstname, p.lastname, sum(h.subtotal) AS subtotal
FROM sales.salesorderheader h
JOIN person.person p ON p.businessentityid = h.salespersonid
GROUP BY p.businessentityid, p.firstname, p.lastname
ORDER BY subtotal DESC LIMIT 5
```

**Answer** (5 rows):

- Linda | Mitchell | 10,367,007.4265
- Jillian | Carson | 10,065,803.5404
- Michael | Blythe | 9,293,903.0046
- Jae | Pak | 8,503,338.6457
- Tsvi | Reiter | 7,171,012.7501

### q30. Which 10 stores have the highest total order subtotal? Show the store name and subtotal.

```sql
SELECT s.name, sum(h.subtotal) AS subtotal
FROM sales.salesorderheader h
JOIN sales.customer c USING (customerid)
JOIN sales.store s ON s.businessentityid = c.storeid
GROUP BY s.businessentityid, s.name
ORDER BY subtotal DESC LIMIT 10
```

**Answer** (10 rows):

- Brakes and Gears | 877,107.1923
- Excellent Riding Supplies | 853,849.1795
- Vigorous Exercise Company | 841,908.7707
- Totes & Baskets Company | 816,755.5763
- Retail Mall | 799,277.895

### q31. How many current employees are in each department today?

```sql
SELECT d.name, count(*)
FROM humanresources.employeedepartmenthistory h
JOIN humanresources.department d USING (departmentid)
JOIN humanresources.employee e USING (businessentityid)
WHERE h.enddate IS NULL AND e.currentflag
GROUP BY d.name
```

**Answer** (16 rows):

- Document Control | 5
- Engineering | 6
- Executive | 2
- Facilities and Maintenance | 7
- Finance | 10

### q32. How many orders were shipped to each country? Show the country name and number of orders.

```sql
SELECT cr.name, count(*)
FROM sales.salesorderheader h
JOIN person.address a ON a.addressid = h.shiptoaddressid
JOIN person.stateprovince sp USING (stateprovinceid)
JOIN person.countryregion cr USING (countryregioncode)
GROUP BY cr.name
```

**Answer** (6 rows):

- Australia | 6,843
- Canada | 4,067
- France | 2,672
- Germany | 2,623
- United Kingdom | 3,219

### q33. Which 5 vendors have we spent the most with, based on purchase order subtotals? Show the vendor name and total.

```sql
SELECT v.name, sum(h.subtotal) AS total
FROM purchasing.purchaseorderheader h
JOIN purchasing.vendor v ON v.businessentityid = h.vendorid
GROUP BY v.businessentityid, v.name
ORDER BY total DESC LIMIT 5
```

**Answer** (5 rows):

- Superior Bicycles | 4,555,897.5
- Professional Athletic Consultants | 3,058,774.95
- Chicago City Saddles | 3,029,108.775
- Jackson Authority | 2,553,243.0
- Vision Cycles, Inc. | 2,513,742.0

### q34. How many units were scrapped for each scrap reason, from most to least?

```sql
SELECT r.name, sum(w.scrappedqty) AS units
FROM production.workorder w
JOIN production.scrapreason r USING (scrapreasonid)
GROUP BY r.name
ORDER BY units DESC
```

**Answer** (16 rows):

- Paint process failed | 1,271
- Trim length too long | 981
- Thermoform temperature too low | 876
- Drill size too small | 826
- Wheel misaligned | 804

### q35. How many products have never been sold?

```sql
SELECT count(*) FROM production.product p
WHERE NOT EXISTS (
  SELECT 1 FROM sales.salesorderdetail d WHERE d.productid = p.productid
)
```

**Answer:** 238

### q36. How many orders list each sales reason? Show the reason name and number of orders.

```sql
SELECT r.name, count(*)
FROM sales.salesorderheadersalesreason hr
JOIN sales.salesreason r USING (salesreasonid)
GROUP BY r.name
```

**Answer** (7 rows):

- Manufacturer | 1,746
- On Promotion | 3,515
- Other | 1,395
- Price | 17,473
- Quality | 1,551

### q37. Which products have an average review rating below 4? Show the product name and average rating.

```sql
SELECT p.name, avg(r.rating)
FROM production.productreview r
JOIN production.product p USING (productid)
GROUP BY p.productid, p.name
HAVING avg(r.rating) < 4
```

**Answer:** HL Mountain Pedal | 3.0

### q38. How many units of stock are held at each location? Show the location name and units.

```sql
SELECT l.name, sum(i.quantity)
FROM production.productinventory i
JOIN production.location l USING (locationid)
GROUP BY l.name
```

**Answer** (14 rows):

- Debur and Polish | 958
- Final Assembly | 20,419
- Finished Goods Storage | 17,319
- Frame Forming | 13,584
- Frame Welding | 5,165

### q39. How many products have total stock across all locations below their reorder point? Ignore products with no stock records.

```sql
SELECT count(*) FROM (
  SELECT p.productid
  FROM production.product p
  JOIN production.productinventory i USING (productid)
  GROUP BY p.productid, p.reorderpoint
  HAVING sum(i.quantity) < p.reorderpoint
) low
```

**Answer:** 7

### q40. What is the average list price in each bike subcategory? Show the subcategory name and average price.

```sql
SELECT s.name, avg(p.listprice)
FROM production.product p
JOIN production.productsubcategory s USING (productsubcategoryid)
JOIN production.productcategory c USING (productcategoryid)
WHERE c.name = 'Bikes'
GROUP BY s.name
```

**Answer** (3 rows):

- Mountain Bikes | 1,683.365
- Road Bikes | 1,597.45
- Touring Bikes | 1,425.2482

### q41. How many customers have placed at least one order?

```sql
SELECT count(DISTINCT customerid) FROM sales.salesorderheader
```

**Answer:** 19,119

### q42. How many sales orders used each shipping method? Show the method name and number of orders.

```sql
SELECT m.name, count(*)
FROM sales.salesorderheader h
JOIN purchasing.shipmethod m USING (shipmethodid)
GROUP BY m.name
```

**Answer** (2 rows):

- CARGO TRANSPORT 5 | 3,806
- XRQ - TRUCK GROUND | 27,659

### q43. How much money did discounts take off sales order lines in total?

```sql
SELECT sum(orderqty * unitprice * unitpricediscount) FROM sales.salesorderdetail
```

**Answer:** 527,507.9135

### q44. Which 5 cities received the most orders? Show the city and number of orders.

```sql
SELECT a.city, count(*) AS orders
FROM sales.salesorderheader h
JOIN person.address a ON a.addressid = h.shiptoaddressid
GROUP BY a.city
ORDER BY orders DESC LIMIT 5
```

**Answer** (5 rows):

- London | 756
- Paris | 575
- Cliffside | 414
- Berlin | 271
- Bellingham | 263

### q45. Which 3 vendors had the most rejected units on their purchase orders? Show the vendor name and rejected units.

```sql
SELECT v.name, sum(d.rejectedqty) AS rejected
FROM purchasing.purchaseorderdetail d
JOIN purchasing.purchaseorderheader h USING (purchaseorderid)
JOIN purchasing.vendor v ON v.businessentityid = h.vendorid
GROUP BY v.businessentityid, v.name
ORDER BY rejected DESC LIMIT 3
```

**Answer** (3 rows):

- SUPERSALES INC. | 6,373.0
- Vision Cycles, Inc. | 3,049.0
- Proseware, Inc. | 2,994.0

## Hard

### q46. What was the percentage growth in total order subtotal from 2023 to 2024?

```sql
SELECT 100.0 * (sum(subtotal) FILTER (WHERE extract(year FROM orderdate) = 2024)
  / sum(subtotal) FILTER (WHERE extract(year FROM orderdate) = 2023) - 1)
FROM sales.salesorderheader
```

**Answer:** 38.1807

### q47. What is the best-selling product by units in each product category? Show category, product name and units.

```sql
WITH sold AS (
  SELECT c.name AS category, p.name AS product, sum(d.orderqty) AS units
  FROM sales.salesorderdetail d
  JOIN production.product p USING (productid)
  JOIN production.productsubcategory s USING (productsubcategoryid)
  JOIN production.productcategory c USING (productcategoryid)
  GROUP BY c.name, p.productid, p.name
), ranked AS (
  SELECT *, rank() OVER (PARTITION BY category ORDER BY units DESC) AS position FROM sold
)
SELECT category, product, units FROM ranked WHERE position = 1
```

**Answer** (4 rows):

- Accessories | Water Bottle - 30 oz. | 6,815
- Bikes | Mountain-200 Black, 38 | 2,977
- Clothing | AWC Logo Cap | 8,311
- Components | LL Road Frame - Black, 52 | 1,581

### q48. What percentage of total order subtotal comes from each sales territory? Show the territory name and percentage.

```sql
SELECT t.name, 100.0 * sum(h.subtotal) / sum(sum(h.subtotal)) OVER ()
FROM sales.salesorderheader h
JOIN sales.salesterritory t USING (territoryid)
GROUP BY t.name
```

**Answer** (10 rows):

- Australia | 9.7002
- Canada | 14.8897
- Central | 7.2001
- France | 6.6015
- Germany | 4.4748

### q49. For each month of 2024, show the month number (1 to 12), the order subtotal and the running total for the year, in date order.

```sql
WITH monthly AS (
  SELECT extract(month FROM orderdate)::int AS month, sum(subtotal) AS subtotal
  FROM sales.salesorderheader
  WHERE orderdate >= '2024-01-01' AND orderdate < '2025-01-01'
  GROUP BY month
)
SELECT month, subtotal, sum(subtotal) OVER (ORDER BY month) FROM monthly ORDER BY month
```

**Answer** (12 rows):

- 1 | 2,087,872.4623 | 2,087,872.4623
- 2 | 2,343,260.2335 | 4,431,132.6958
- 3 | 3,407,037.4116 | 7,838,170.1074
- 4 | 2,533,057.4108 | 10,371,227.5182
- 5 | 3,258,341.1307 | 13,629,568.6489

### q50. How many customers have placed more than one order, and what percentage of all ordering customers is that?

```sql
WITH per_customer AS (
  SELECT customerid, count(*) AS orders FROM sales.salesorderheader GROUP BY customerid
)
SELECT count(*) FILTER (WHERE orders > 1),
       100.0 * count(*) FILTER (WHERE orders > 1) / count(*)
FROM per_customer
```

**Answer:** 7,470 | 39.0711

### q51. Which salespeople had a lower order subtotal in 2024 than in 2023? Only include people with orders in both years. Show first and last name.

```sql
WITH yearly AS (
  SELECT salespersonid,
         sum(subtotal) FILTER (WHERE extract(year FROM orderdate) = 2023) AS y2023,
         sum(subtotal) FILTER (WHERE extract(year FROM orderdate) = 2024) AS y2024
  FROM sales.salesorderheader
  WHERE salespersonid IS NOT NULL
  GROUP BY salespersonid
)
SELECT p.firstname, p.lastname
FROM yearly y JOIN person.person p ON p.businessentityid = y.salespersonid
WHERE y.y2024 < y.y2023
```

**Answer** (3 rows):

- Jillian | Carson
- Pamela | Ansman-Wolfe
- Tsvi | Reiter

### q52. What is the gross profit by product category, using each product's current standard cost? Profit is revenue after discounts minus cost.

```sql
SELECT c.name, sum(d.orderqty * d.unitprice * (1 - d.unitpricediscount) - d.orderqty * p.standardcost) AS profit
FROM sales.salesorderdetail d
JOIN production.product p USING (productid)
JOIN production.productsubcategory s USING (productsubcategoryid)
JOIN production.productcategory c USING (productcategoryid)
GROUP BY c.name
```

**Answer** (4 rows):

- Accessories | 636,394.2602
- Bikes | 7,936,394.0159
- Clothing | 308,882.1671
- Components | 490,233.1831

### q53. Which 5 pairs of different products appear together in the most orders? Show both product names and the number of orders.

```sql
SELECT p1.name, p2.name, count(DISTINCT a.salesorderid) AS orders
FROM sales.salesorderdetail a
JOIN sales.salesorderdetail b ON b.salesorderid = a.salesorderid AND b.productid > a.productid
JOIN production.product p1 ON p1.productid = a.productid
JOIN production.product p2 ON p2.productid = b.productid
GROUP BY p1.productid, p1.name, p2.productid, p2.name
ORDER BY orders DESC LIMIT 5
```

**Answer** (5 rows):

- Water Bottle - 30 oz. | Mountain Bottle Cage | 1,692
- Water Bottle - 30 oz. | Road Bottle Cage | 1,521
- AWC Logo Cap | Long-Sleeve Logo Jersey, L | 1,172
- AWC Logo Cap | Water Bottle - 30 oz. | 1,019
- Sport-100 Helmet, Blue | AWC Logo Cap | 1,011

### q54. How many customers who ordered in 2023 also ordered in 2024?

```sql
SELECT count(*) FROM (
  SELECT customerid FROM sales.salesorderheader WHERE extract(year FROM orderdate) = 2023
  INTERSECT
  SELECT customerid FROM sales.salesorderheader WHERE extract(year FROM orderdate) = 2024
) both_years
```

**Answer:** 1,806

### q55. What is the average current hourly pay rate in each department for current employees? Show the department name and average rate.

```sql
WITH latest_pay AS (
  SELECT DISTINCT ON (businessentityid) businessentityid, rate
  FROM humanresources.employeepayhistory
  ORDER BY businessentityid, ratechangedate DESC
)
SELECT d.name, avg(lp.rate)
FROM humanresources.employeedepartmenthistory h
JOIN humanresources.department d USING (departmentid)
JOIN humanresources.employee e USING (businessentityid)
JOIN latest_pay lp USING (businessentityid)
WHERE h.enddate IS NULL AND e.currentflag
GROUP BY d.name
```

**Answer** (16 rows):

- Document Control | 14.3885
- Engineering | 40.1442
- Executive | 92.7981
- Facilities and Maintenance | 13.0316
- Finance | 23.9351

### q56. Which month had the highest total order subtotal? Show the year, the month number (1 to 12) and the subtotal.

```sql
SELECT extract(year FROM orderdate)::int AS year, extract(month FROM orderdate)::int AS month,
       sum(subtotal) AS subtotal
FROM sales.salesorderheader
GROUP BY year, month
ORDER BY subtotal DESC LIMIT 1
```

**Answer:** 2025 | 4 | 5,222,758.7423

### q57. How much higher is the median order subtotal for orders not placed online than for online orders?

```sql
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY subtotal) FILTER (WHERE NOT onlineorderflag)
     - percentile_cont(0.5) WITHIN GROUP (ORDER BY subtotal) FILTER (WHERE onlineorderflag)
FROM sales.salesorderheader
```

**Answer:** 7,662.1149

### q58. Which products are supplied by exactly 3 different vendors? Show the product names.

```sql
SELECT p.name
FROM purchasing.productvendor pv
JOIN production.product p USING (productid)
GROUP BY p.productid, p.name
HAVING count(DISTINCT pv.businessentityid) = 3
```

**Answer** (43 rows):

- Chainring Bolts
- Chainring Nut
- Chainring
- External Lock Washer 1
- External Lock Washer 3

### q59. For customers with at least two orders, what is the average number of days between a customer's first and second order? Give a single number.

```sql
WITH numbered AS (
  SELECT customerid, orderdate,
         row_number() OVER (PARTITION BY customerid ORDER BY orderdate, salesorderid) AS n
  FROM sales.salesorderheader
)
SELECT avg(b.orderdate::date - a.orderdate::date)
FROM numbered a JOIN numbered b USING (customerid)
WHERE a.n = 1 AND b.n = 2
```

**Answer:** 373.385

### q60. What percentage of work orders finished after their due date?

```sql
SELECT 100.0 * count(*) FILTER (WHERE enddate > duedate) / count(*) FROM production.workorder
```

**Answer:** 31.3951
