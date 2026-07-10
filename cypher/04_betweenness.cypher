MATCH (v:Site)
SET v.betweenness = 0.0;

CALL {
  MATCH (x:Site)
  RETURN count(x) AS n
}
MATCH (s:Site)
MATCH (t:Site)
WHERE elementId(s) < elementId(t)
OPTIONAL MATCH p = allShortestPaths((s)-[:CONNECTED*]-(t))
WITH n, s, t, [path IN collect(p) WHERE path IS NOT NULL] AS paths
WHERE size(paths) > 0
WITH n, s, t, size(paths) AS sigma, paths
UNWIND paths AS p
UNWIND nodes(p)[1..-1] AS v
WITH n, s, t, v, sigma, count(*) AS sigma_v
WITH n, v, sum(toFloat(sigma_v) / toFloat(sigma)) AS raw_score
SET v.betweenness = CASE
  WHEN n <= 2 THEN 0.0
  ELSE (2.0 * raw_score) / toFloat((n - 1) * (n - 2))
END;
