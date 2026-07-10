MATCH (s:Site)
RETURN s.domain AS domain,
       s.degree AS degree,
       s.strength AS strength,
       s.in_degree AS in_degree,
       s.out_degree AS out_degree,
       s.closeness AS closeness,
       s.betweenness AS betweenness,
       s.eigenvector AS eigenvector,
       s.pagerank AS pagerank,
       s.community AS community,
       s.document_count AS document_count,
       s.in_link_mentions AS in_link_mentions,
       s.out_link_mentions AS out_link_mentions
ORDER BY s.pagerank DESC;
