MATCH (x:Site)
WITH count(x) AS n,
     coalesce(sum(CASE WHEN coalesce(x.out_strength, 0.0) = 0.0
                       THEN coalesce(x.pagerank, 0.0) ELSE 0.0 END), 0.0) AS dangling_mass
MATCH (v:Site)
OPTIONAL MATCH (u:Site)-[r:LINKS_TO]->(v)
WITH n, dangling_mass, v, coalesce(v.pagerank, 0.0) AS old_value,
     coalesce(sum(
       CASE WHEN coalesce(u.out_strength, 0.0) = 0.0 THEN 0.0
            ELSE coalesce(u.pagerank, 0.0) * toFloat(r.weight) / u.out_strength END
     ), 0.0) AS incoming
WITH v, old_value,
     CASE WHEN n = 0 THEN 0.0
          ELSE (1.0 - 0.85) / toFloat(n)
             + 0.85 * (incoming + dangling_mass / toFloat(n)) END AS raw_value
WITH collect({node: v, old: old_value, raw: raw_value}) AS rows,
     sum(raw_value) AS total
UNWIND rows AS row
WITH row, CASE WHEN total = 0.0 THEN 0.0 ELSE row.raw / total END AS new_value
SET row.node.pagerank = new_value
RETURN max(abs(new_value - row.old)) AS max_delta;
