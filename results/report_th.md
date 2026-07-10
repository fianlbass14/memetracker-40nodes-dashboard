# HW2: Big Data Network Analysis — MemeTracker April 2009

## 1. Dataset และการสร้างกราฟ

ใช้ไฟล์ `quotes_2009-04.txt.gz` ของ SNAP MemeTracker โดยข้อมูลแต่ละเอกสารประกอบด้วย URL (`P`), เวลา (`T`), วลี (`Q`) และลิงก์ออก (`L`) จากนั้นรวม URL เป็นระดับโดเมนเพื่อให้การคำนวณด้วย Cypher ล้วนทำได้จริงบนเครื่องทั่วไป

- โหนด: `Site` หนึ่งโหนดต่อหนึ่งโดเมน
- ความสัมพันธ์มีทิศทาง: `LINKS_TO` พร้อม `weight` เท่ากับจำนวนลิงก์จากโดเมนต้นทางไปปลายทาง
- ความสัมพันธ์ไม่สนทิศทางสำหรับ shortest-path/community: `CONNECTED` โดยรวมค่าน้ำหนักสองทิศทาง
- จำนวนเอกสารที่อ่านสูงสุด: **50000**
- จำนวนโดเมนที่ขอเลือก (`top-sites`): **40**
- Minimum edge weight: **1**
- จำนวนเอกสารที่อ่านจริง: **50000**
- จำนวนโหนดที่วิเคราะห์หลังกรอง: **40**
- จำนวนความสัมพันธ์ `CONNECTED`: **36**

การลดขนาดกราฟใช้เอกสารช่วงต้น **50000** รายการและเลือกโดเมนสูงสุด **40** โหนดตามค่าที่ระบุใน metadata ของผลลัพธ์ โหนดที่ไม่มี edge หลังการกรองยังคงถูกเก็บไว้เพื่อรักษาจำนวนโดเมนตาม `top-sites`

## 2. วิธีคำนวณ

ค่าทั้งหมดคำนวณใน Neo4j ด้วย Cypher และบันทึกเป็น property ของโหนด/ความสัมพันธ์ ส่วน Python ใช้เพียงสั่งรัน query, export CSV และสร้างภาพ

- Degree: จำนวนเพื่อนบ้านในกราฟ `CONNECTED`
- Closeness: normalized closeness แบบปรับสำหรับกราฟไม่เชื่อมทั้งหมด
- Betweenness: สัดส่วนของ all-shortest-paths ที่ผ่านโหนดนั้น และ normalize สำหรับกราฟไม่กำกับ
- Bridges: ความสัมพันธ์ที่ไม่มีเส้นทางอื่นเชื่อมปลายทั้งสองเมื่อไม่นับความสัมพันธ์นั้น
- Eigenvector: power iteration บน adjacency matrix แบบถ่วงน้ำหนัก
- PageRank: weighted directed PageRank, damping factor = 0.85 และจัดการ dangling nodes
- Louvain: local-moving modularity optimization ทำซ้ำจนไม่มีโหนดย้ายชุมชนหรือถึงจำนวนรอบสูงสุด

## 3. ผลลัพธ์ Centrality

## Degree

| อันดับ | Domain | degree |
|---:|---|---:|
| 1 | craigslist.org | 8 |
| 2 | youtube.com | 8 |
| 3 | en.wikipedia.org | 5 |
| 4 | golivewire.com | 4 |
| 5 | lostpedia.wikia.com | 3 |
| 6 | prolifeblogs.com | 3 |
| 7 | uncyclopedia.wikia.com | 3 |
| 8 | newsticker.welt.de | 2 |
| 9 | welt.de | 2 |
| 10 | twitter.com | 2 |

![degree](degree_top20.png)
## Closeness

| อันดับ | Domain | closeness |
|---:|---|---:|
| 1 | youtube.com | 0.24311491 |
| 2 | craigslist.org | 0.20512821 |
| 3 | golivewire.com | 0.20512821 |
| 4 | lostpedia.wikia.com | 0.19306184 |
| 5 | uncyclopedia.wikia.com | 0.19306184 |
| 6 | en.wikipedia.org | 0.18754579 |
| 7 | mahalo.com | 0.18233618 |
| 8 | rss.rssad.jp | 0.18233618 |
| 9 | mashget.com | 0.16410256 |
| 10 | prolifeblogs.com | 0.16410256 |

![closeness](closeness_top20.png)
## Betweenness

| อันดับ | Domain | betweenness |
|---:|---|---:|
| 1 | youtube.com | 0.091977808 |
| 2 | golivewire.com | 0.043079922 |
| 3 | craigslist.org | 0.037786775 |
| 4 | en.wikipedia.org | 0.037291948 |
| 5 | prolifeblogs.com | 0.026330784 |
| 6 | lostpedia.wikia.com | 0.024501425 |
| 7 | uncyclopedia.wikia.com | 0.024501425 |
| 8 | 1.bp.blogspot.com | 0.011306043 |
| 9 | mashget.com | 0.0066726646 |
| 10 | mahalo.com | 0.0042585095 |

![betweenness](betweenness_top20.png)
## Eigenvector

| อันดับ | Domain | eigenvector |
|---:|---|---:|
| 1 | gocollegeforums.com | 0.71051818 |
| 2 | golivewire.com | 0.70356764 |
| 3 | youtube.com | 0.008648318 |
| 4 | mashget.com | 0.0066438015 |
| 5 | twitter.com | 0.0056399927 |
| 6 | global-investment-institute.com | 0.001624517 |
| 7 | articlesbase.com | 0.001624517 |
| 8 | mahalo.com | 0.0006335509 |
| 9 | 1.bp.blogspot.com | 0.00026933976 |
| 10 | rss.rssad.jp | 3.2473824e-05 |

![eigenvector](eigenvector_top20.png)
## Pagerank

| อันดับ | Domain | pagerank |
|---:|---|---:|
| 1 | craigslist.org | 0.12864123 |
| 2 | youtube.com | 0.070248283 |
| 3 | newsticker.welt.de | 0.056445461 |
| 4 | ad.doubleclick.net | 0.03051106 |
| 5 | global-investment-institute.com | 0.03051106 |
| 6 | simplelogica.net | 0.03051106 |
| 7 | welt.de | 0.03051106 |
| 8 | gocollegeforums.com | 0.030358627 |
| 9 | lostpedia.com | 0.030226707 |
| 10 | uncyclopedia.org | 0.030050991 |

![pagerank](pagerank_top20.png)


## 4. Bridges

พบ bridge edges จำนวน **18** เส้น ความสัมพันธ์เหล่านี้เป็นจุดเชื่อมที่เมื่อเอาออกแล้วปลายทั้งสองจะไม่สามารถเชื่อมถึงกันผ่านเส้นทางอื่นในกราฟตัวอย่าง

![bridges](bridges_network.png)

## 5. Louvain Community Detection

พบชุมชนจำนวน **24** ชุมชน และ modularity หลังจบ local-moving phase เท่ากับ **-0.072958**

![louvain](louvain_network.png)

![community sizes](louvain_community_sizes.png)

## 6. ข้อจำกัด

ผลลัพธ์นี้เป็นกราฟระดับโดเมนและเป็น induced subgraph ที่สร้างจากตัวอย่างเอกสาร ไม่ใช่กราฟเอกสารทั้งเดือน การใช้ pure Cypher ทำให้ betweenness, closeness และ bridge detection มีต้นทุนสูงมาก จึงต้องจำกัดจำนวนโหนด นอกจากนี้ส่วน Louvain ที่ใช้เป็น local-moving phase โดยไม่มี multilevel graph coarsening จึงควรอธิบายเป็น Louvain phase 1 ในรายงาน

## 7. แหล่งข้อมูล

- SNAP MemeTracker: https://snap.stanford.edu/data/memetracker9.html
- Dataset file: https://snap.stanford.edu/data/bigdata/memetracker9/quotes_2009-04.txt.gz
