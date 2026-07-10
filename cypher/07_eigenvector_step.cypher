MATCH (s:Site)
OPTIONAL MATCH (s)-[r:CONNECTED]-(neighbor:Site)
WITH s,
     coalesce(s.eigenvector, 0.0) AS old_value,
     coalesce(sum(toFloat(r.weight) * coalesce(neighbor.eigenvector, 0.0)), 0.0) AS raw_value
WITH collect({node: s, old: old_value, raw: raw_value}) AS rows,
     sqrt(sum(raw_value * raw_value)) AS norm
UNWIND rows AS row
WITH row, CASE WHEN norm = 0.0 THEN 0.0 ELSE row.raw / norm END AS new_value
SET row.node.eigenvector = new_value
RETURN max(abs(new_value - row.old)) AS max_delta;
