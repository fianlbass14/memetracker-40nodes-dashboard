CALL {
  MATCH (x:Site)
  RETURN count(x) AS n
}
MATCH (s:Site)
MATCH (t:Site)
WHERE s <> t
OPTIONAL MATCH p = shortestPath((s)-[:CONNECTED*]-(t))
WITH n, s, count(p) AS reachable, coalesce(sum(length(p)), 0) AS total_distance
SET s.closeness = CASE
  WHEN n <= 1 OR reachable = 0 OR total_distance = 0 THEN 0.0
  ELSE (toFloat(reachable) / toFloat(total_distance))
       * (toFloat(reachable) / toFloat(n - 1))
END;
