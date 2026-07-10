MATCH ()-[r:CONNECTED]->()
WITH coalesce(sum(toFloat(r.weight)), 0.0) AS m
CALL {
  MATCH (a:Site)-[r:CONNECTED]->(b:Site)
  WHERE a.community = b.community
  RETURN coalesce(sum(toFloat(r.weight)), 0.0) AS internal_weight
}
CALL {
  MATCH (s:Site)
  WITH s.community AS community, sum(s.louvain_degree) AS total_degree
  RETURN collect(total_degree) AS community_totals
}
RETURN CASE WHEN m = 0.0 THEN 0.0
            ELSE internal_weight / m
               - reduce(q = 0.0, total IN community_totals |
                   q + (total / (2.0 * m)) * (total / (2.0 * m)))
       END AS modularity;
