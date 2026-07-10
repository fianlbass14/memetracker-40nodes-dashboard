MATCH (a:Site)-[r:CONNECTED]->(b:Site)
WITH a, b, r, EXISTS {
  MATCH p = (a)-[:CONNECTED*1..]-(b)
  WHERE none(edge IN relationships(p) WHERE elementId(edge) = elementId(r))
} AS has_alternative_path
SET r.is_bridge = NOT has_alternative_path;
