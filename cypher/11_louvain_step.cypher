MATCH ()-[edge:CONNECTED]->()
WITH coalesce(sum(toFloat(edge.weight)), 0.0) AS m
MATCH (member:Site)
WITH m, member.community AS community, sum(member.louvain_degree) AS total_degree
WITH m, collect({community: community, total_degree: total_degree}) AS community_stats
MATCH (s:Site)
OPTIONAL MATCH (s)-[:CONNECTED]-(neighbor:Site)
WITH m, community_stats, s,
     [c IN collect(DISTINCT neighbor.community) WHERE c IS NOT NULL] + [s.community] AS candidates
UNWIND candidates AS candidate
WITH DISTINCT m, community_stats, s, candidate
OPTIONAL MATCH (s)-[r:CONNECTED]-(neighbor:Site)
WHERE neighbor.community = candidate
WITH m, community_stats, s, candidate,
     coalesce(sum(toFloat(r.weight)), 0.0) AS k_in
WITH m, s, candidate, k_in,
     head([item IN community_stats
           WHERE item.community = candidate | item.total_degree])
     - CASE WHEN candidate = s.community THEN s.louvain_degree ELSE 0.0 END AS sigma_total
WITH s, candidate,
     CASE WHEN m = 0.0 THEN 0.0
          ELSE k_in - (s.louvain_degree * sigma_total) / (2.0 * m) END AS score,
     CASE WHEN candidate = s.community THEN 1 ELSE 0 END AS keep_current
ORDER BY s.domain, score DESC, keep_current DESC, candidate ASC
WITH s, head(collect({community: candidate, score: score})) AS best
WITH collect({node: s, old: s.community, new: best.community}) AS updates
UNWIND updates AS update
SET update.node.community = update.new
RETURN sum(CASE WHEN update.old <> update.new THEN 1 ELSE 0 END) AS moved;
