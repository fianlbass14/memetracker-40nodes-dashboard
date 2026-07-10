MATCH (s:Site)
SET s.community = s.domain;

MATCH (s:Site)
OPTIONAL MATCH (s)-[r:CONNECTED]-(neighbor:Site)
WITH s, coalesce(sum(toFloat(r.weight)), 0.0) AS weighted_degree
SET s.louvain_degree = weighted_degree;
