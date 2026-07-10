MATCH (s:Site)
OPTIONAL MATCH (s)-[r:CONNECTED]-(neighbor:Site)
WITH s, count(r) AS degree, coalesce(sum(toFloat(r.weight)), 0.0) AS strength
SET s.degree = degree,
    s.strength = strength;

MATCH (s:Site)
OPTIONAL MATCH (s)-[r:LINKS_TO]->(:Site)
WITH s, count(r) AS out_degree, coalesce(sum(toFloat(r.weight)), 0.0) AS out_strength
SET s.out_degree = out_degree,
    s.out_strength = out_strength;

MATCH (s:Site)
OPTIONAL MATCH (:Site)-[r:LINKS_TO]->(s)
WITH s, count(r) AS in_degree, coalesce(sum(toFloat(r.weight)), 0.0) AS in_strength
SET s.in_degree = in_degree,
    s.in_strength = in_strength;
