CREATE CONSTRAINT site_domain IF NOT EXISTS
FOR (s:Site) REQUIRE s.domain IS UNIQUE;

LOAD CSV WITH HEADERS FROM 'file:///sites.csv' AS row
MERGE (s:Site {domain: row.domain})
SET s.document_count = toInteger(row.document_count),
    s.in_link_mentions = toInteger(row.in_link_mentions),
    s.out_link_mentions = toInteger(row.out_link_mentions);

LOAD CSV WITH HEADERS FROM 'file:///links.csv' AS row
MATCH (a:Site {domain: row.source})
MATCH (b:Site {domain: row.target})
MERGE (a)-[r:LINKS_TO]->(b)
SET r.weight = toInteger(row.weight);

LOAD CSV WITH HEADERS FROM 'file:///connections.csv' AS row
MATCH (a:Site {domain: row.source})
MATCH (b:Site {domain: row.target})
MERGE (a)-[r:CONNECTED]->(b)
SET r.weight = toInteger(row.weight),
    r.is_bridge = false;
