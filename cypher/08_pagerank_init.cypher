MATCH (s:Site)
WITH collect(s) AS sites, count(s) AS n
UNWIND sites AS s
SET s.pagerank = CASE WHEN n = 0 THEN 0.0 ELSE 1.0 / toFloat(n) END;
