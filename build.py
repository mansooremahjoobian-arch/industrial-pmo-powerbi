"""Rebuild synthetic PMO data and Power BI project source; Python standard library."""
from pathlib import Path
import csv, json, hashlib, sqlite3, uuid
from datetime import date

ROOT = Path(__file__).resolve().parent
PROJECTS = [
    ("P01", "Assembly line upgrade", "Automation", "Austria", 620000, .65, .92, .91),
    ("P02", "Warehouse automation", "Automation", "Germany", 480000, .60, .82, .83),
    ("P03", "Substation retrofit", "Energy", "Austria", 760000, .58, 1.03, .97),
    ("P04", "Solar integration", "Energy", "Germany", 390000, .70, .97, 1.04),
    ("P05", "Packaging retrofit", "Manufacturing", "Austria", 270000, .73, 1.06, 1.08),
    ("P06", "Quality inspection cell", "Manufacturing", "Germany", 330000, .64, .89, .94),
    ("P07", "Conveyor modernization", "Automation", "Austria", 420000, .62, .94, 1.02),
    ("P08", "Energy monitoring", "Energy", "Germany", 230000, .68, 1.01, 1.11),
]
MONTHS = [date(2026, m, 1) for m in range(1, 7)]
SHARES = [.10, .13, .17, .20, .21, .19]
PROJ_COLS = ["Project ID", "Project", "Workstream", "Country", "BAC"]
MONTH_COLS = ["Month", "Period"]
FACT_COLS = ["Project ID", "Month", "PV", "EV", "AC"]
METRICS = {
    "Budget at completion": ("SUM(Projects[BAC])", "€#,##0"),
    "Planned value": ("SUM(Progress[PV])", "€#,##0"),
    "Earned value": ("SUM(Progress[EV])", "€#,##0"),
    "Actual cost": ("SUM(Progress[AC])", "€#,##0"),
    "Cumulative PV": ("VAR EndMonth = MAX(Periods[Month]) RETURN CALCULATE([Planned value], FILTER(ALL(Periods), Periods[Month] <= EndMonth))", "€#,##0"),
    "Cumulative EV": ("VAR EndMonth = MAX(Periods[Month]) RETURN CALCULATE([Earned value], FILTER(ALL(Periods), Periods[Month] <= EndMonth))", "€#,##0"),
    "Cumulative AC": ("VAR EndMonth = MAX(Periods[Month]) RETURN CALCULATE([Actual cost], FILTER(ALL(Periods), Periods[Month] <= EndMonth))", "€#,##0"),
    "CPI": ("DIVIDE([Cumulative EV], [Cumulative AC])", "0.00"),
    "SPI": ("DIVIDE([Cumulative EV], [Cumulative PV])", "0.00"),
    "Cost variance": ("[Cumulative EV] - [Cumulative AC]", "€#,##0;-€#,##0;€0"),
    "Schedule variance": ("[Cumulative EV] - [Cumulative PV]", "€#,##0;-€#,##0;€0"),
    "Forecast EAC": ("SUMX(VALUES(Projects[Project ID]), DIVIDE(CALCULATE([Budget at completion]), CALCULATE([CPI])))", "€#,##0"),
    "Forecast overrun": ("[Forecast EAC] - [Budget at completion]", "€#,##0;-€#,##0;€0"),
    "Projects at risk": ("COUNTROWS(FILTER(VALUES(Projects[Project ID]), CALCULATE([CPI]) < 0.9 || CALCULATE([SPI]) < 0.9)) + 0", "0"),
    "Earned progress": ("DIVIDE([Cumulative EV], [Budget at completion])", "0.0%"),
}

def generate():
    projects=[p[:5] for p in PROJECTS]
    periods=[(m,m.strftime("%Y-%m")) for m in MONTHS]
    facts=[]
    for i,p in enumerate(PROJECTS):
        pid, _, _, _, budget, completion, spi, cpi = p
        for j,(m,w) in enumerate(zip(MONTHS,SHARES)):
            pv=round(budget*completion*w)
            ev=round(pv*(spi + (j-2.5)*.012 + ((i+j)%3-1)*.008))
            ac=round(ev/(cpi + ((j+i)%4-1.5)*.014))
            facts.append((pid,m,pv,ev,ac))
    return projects, periods, facts

def write_csv(name,cols,rows,folder="data"):
    path=ROOT/folder/name
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",newline="",encoding="utf-8") as f:
        writer=csv.writer(f);writer.writerow(cols);writer.writerows(rows)

def summarize(projects, facts, end, workstream=None, project=None):
    selected = [p for p in projects if (not workstream or p[2]==workstream) and (not project or p[0]==project)]
    result=[]
    for pid,name,stream,country,bac in selected:
        vals=[r for r in facts if r[0]==pid and r[1]<=end]
        pv,ev,ac=[sum(r[i] for r in vals) for i in [2,3,4]]
        cpi,spi=ev/ac,ev/pv
        eac=bac/cpi
        result.append(dict(id=pid,name=name,stream=stream,country=country,bac=bac,pv=pv,ev=ev,ac=ac,cpi=cpi,spi=spi,eac=eac,overrun=eac-bac,cv=ev-ac,sv=ev-pv,risk=cpi<.9 or spi<.9))
    totals={k:sum(r[k] for r in result) for k in ["bac","pv","ev","ac","eac","overrun","cv","sv"]}
    totals.update(cpi=totals["ev"]/totals["ac"],spi=totals["ev"]/totals["pv"],risk=sum(r["risk"] for r in result),progress=totals["ev"]/totals["bac"])
    return totals,result

def dump(path,obj):
    file=ROOT/path;file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

def mval(x):
    if isinstance(x,date): return f"#date({x.year}, {x.month}, {x.day})"
    if isinstance(x,str): return '"'+x.replace('"','""')+'"'
    return str(x)

def tab(name,cols,rows,types,hidden=(),key=None,measures=False):
    types_m={"string":"type text","int64":"Int64.Type","dateTime":"type date"}
    ml=["let", "    Source = #table("+ "{"+", ".join(mval(c) for c in cols)+"}, {"]
    ml += ["        {"+", ".join(mval(v) for v in r)+"}"+("," if i<len(rows)-1 else "") for i,r in enumerate(rows)]
    ml += ["    }),", "    Typed = Table.TransformColumnTypes(Source, {"+", ".join("{"+mval(c)+", "+types_m[t]+"}" for c,t in zip(cols,types))+"})","in","    Typed"]
    c=[]
    for col,dtype in zip(cols,types):
        item={"name":col,"dataType":dtype,"sourceColumn":col,"summarizeBy":"none","lineageTag":str(uuid.uuid5(uuid.NAMESPACE_URL,name+"/"+col))}
        if col in hidden:item["isHidden"]=True
        if col==key:item["isKey"]=True
        if dtype=="int64":item["formatString"]="#,##0"
        if dtype=="dateTime":item["formatString"]="MMM yyyy"
        if col=="Period":item["sortByColumn"]="Month"
        c.append(item)
    obj={"name":name,"lineageTag":str(uuid.uuid5(uuid.NAMESPACE_URL,name)),"columns":c,"partitions":[{"name":name,"mode":"import","source":{"type":"m","expression":ml}}]}
    if measures:
        obj["measures"]=[{"name":n,"expression":ex,"formatString":fmt,"lineageTag":str(uuid.uuid5(uuid.NAMESPACE_URL,"measure/"+n))} for n,(ex,fmt) in METRICS.items()]
    return obj

BASE="https://developer.microsoft.com/json-schemas/fabric/"
REP=BASE+"item/report/"
DEF=REP+"definition/"
PB="PowerBI/"
NAME="IndustrialPMO"
REPORT=PB+NAME+".Report/"
MODEL=PB+NAME+".SemanticModel/"
def with_schema(schema,**kwargs):return {"$schema":schema,**kwargs}
def uid(s):return hashlib.sha256(s.encode()).hexdigest()[:20]
def proj(table,field,kind):
    return {"field":{kind:{"Expression":{"SourceRef":{"Entity":table}},"Property":field}},"queryRef":f"{table}.{field}","nativeQueryRef":field,**({"active":True} if kind=="Column" else {})}
def col(table,field):return proj(table,field,"Column")
def measure(field):return proj("Progress",field,"Measure")
def literal(s):return {"expr":{"Literal":{"Value":s}}}
def make_report(projects,periods,facts):
    dump(PB+NAME+".pbip",with_schema(BASE+"pbip/pbipProperties/1.0.0/schema.json",version="1.0",artifacts=[{"report":{"path":NAME+".Report"}}],settings={"enableAutoRecovery":True}))
    dump(REPORT+"definition.pbir",with_schema(REP+"definitionProperties/2.0.0/schema.json",version="4.0",datasetReference={"byPath":{"path":"../"+NAME+".SemanticModel"}}))
    dump(MODEL+"definition.pbism",{"version":"4.0","settings":{}})
    model={"compatibilityLevel":1600,"model":{"culture":"en-US","sourceQueryCulture":"en-US","defaultPowerBIDataSourceVersion":"powerBI_V3","discourageImplicitMeasures":True,"dataAccessOptions":{"legacyRedirects":True,"returnErrorValuesAsNull":True},"annotations":[{"name":"PBI_QueryOrder","value":json.dumps(["Projects","Periods","Progress"])},{"name":"__PBI_TimeIntelligenceEnabled","value":"0"}],"tables":[
        tab("Projects",PROJ_COLS,projects,["string"]*4+["int64"],hidden=["Project ID"],key="Project ID"),
        tab("Periods",MONTH_COLS,periods,["dateTime","string"],key="Month"),
        tab("Progress",FACT_COLS,facts,["string","dateTime","int64","int64","int64"],hidden=FACT_COLS,measures=True)
    ],"relationships":[{"name":str(uuid.uuid5(uuid.NAMESPACE_URL,"rel/"+t)),"fromTable":"Progress","fromColumn":c,"toTable":t,"toColumn":c,"crossFilteringBehavior":"oneDirection","fromCardinality":"many","toCardinality":"one"} for t,c in [("Projects","Project ID"),("Periods","Month")]]}}
    dump(MODEL+"model.bim",model)
    theme="CY25SU12"
    dump(REPORT+"definition/report.json",with_schema(DEF+"report/3.1.0/schema.json",themeCollection={"baseTheme":{"name":theme,"reportVersionAtImport":{"visual":"2.5.0","report":"3.1.0","page":"2.3.0"},"type":"SharedResources"}},resourcePackages=[{"name":"SharedResources","type":"SharedResources","items":[{"name":theme,"path":f"BaseThemes/{theme}.json","type":"BaseTheme"}]}],settings={"defaultFilterActionIsDataFilter":True,"defaultDrillFilterOtherVisuals":True,"useEnhancedTooltips":True}))
    dump(REPORT+"definition/version.json",with_schema(DEF+"versionMetadata/1.0.0/schema.json",version="2.0.0"))
    ids=[uid("overview"),uid("detail")]
    dump(REPORT+"definition/pages/pages.json",with_schema(DEF+"pagesMetadata/1.0.0/schema.json",pageOrder=ids,activePageName=ids[0]))
    def page(pid,title):
        dump(REPORT+f"definition/pages/{pid}/page.json",with_schema(DEF+"page/2.0.0/schema.json",name=pid,displayName=title,displayOption="FitToPage",height=720,width=1280))
    def visual(pid,label,typ,x,y,w,h,roles,idx,sort=None,title=None):
        vid=uid(pid+label)
        q={"queryState":{r:{"projections":items} for r,items in roles.items()}}
        if sort:q["sortDefinition"]={"sort":[{"field":sort[0]["field"],"direction":sort[1]}],"isDefaultSort":True}
        vis={"visualType":typ,"query":q,"drillFilterOtherVisuals":True}
        if title:vis["visualContainerObjects"]={"title":[{"properties":{"show":literal("true"),"text":literal("'"+title.replace("'","''")+"'")}}]}
        dump(REPORT+f"definition/pages/{pid}/visuals/{vid}/visual.json",with_schema(DEF+"visualContainer/2.0.0/schema.json",name=vid,position={"x":x,"y":y,"width":w,"height":h,"z":idx*1000,"tabOrder":idx*1000},visual=vis))
    for pid,title in zip(ids,["Portfolio performance | synthetic","Project detail | synthetic"]):page(pid,title)
    p=ids[0]
    visual(p,"workstream","slicer",20,16,280,100,{"Values":[col("Projects","Workstream")]},1,title="Workstream")
    visual(p,"country","slicer",312,16,240,100,{"Values":[col("Projects","Country")]},2,title="Country")
    for i,metric in enumerate(["Budget at completion","Cumulative EV","CPI","SPI","Forecast overrun"]):
        visual(p,metric,"card",20+i*250,128,240,114,{"Values":[measure(metric)]},3+i)
    visual(p,"trend","lineChart",20,256,760,444,{"Category":[col("Periods","Period")],"Y":[measure(s) for s in ["Cumulative PV","Cumulative EV","Cumulative AC"]]},8,sort=(col("Periods","Period"),"Ascending"),title="Cumulative value and cost by month")
    visual(p,"variance","clusteredBarChart",794,256,466,444,{"Category":[col("Projects","Project")],"Y":[measure("Cost variance"),measure("Schedule variance")]},9,sort=(measure("Cost variance"),"Ascending"),title="Project cost and schedule variance")
    p=ids[1]
    visual(p,"project","slicer",20,16,400,106,{"Values":[col("Projects","Project")]},1,title="Project")
    visual(p,"month","slicer",432,16,340,106,{"Values":[col("Periods","Period")]},2,title="As of month (latest selected)")
    for i,metric in enumerate(["Cumulative PV","Cumulative EV","Cumulative AC","CPI","SPI"]):
        visual(p,metric,"card",20+i*250,134,240,108,{"Values":[measure(metric)]},3+i)
    visual(p,"table","tableEx",20,256,1240,260,{"Values":[col("Projects","Project"),*[measure(s) for s in ["Budget at completion","CPI","SPI","Cost variance","Schedule variance","Forecast EAC","Forecast overrun"]]]},8,sort=(measure("Forecast overrun"),"Descending"),title="Project exception list")
    for i,metric in enumerate(["Projects at risk","Forecast EAC","Earned progress"]):
        visual(p,metric,"card",20+i*415,532,400,168,{"Values":[measure(metric)]},9+i)
    (ROOT/"PowerBI"/"Measures.dax").write_text("\n\n".join(f"// {n}\n{n} = {ex}" for n,(ex,_) in METRICS.items())+"\n",encoding="utf-8")

def main():
    projects,periods,facts=generate()
    for name,cols,rows in [("projects.csv",PROJ_COLS,projects),("periods.csv",MONTH_COLS,periods),("progress.csv",FACT_COLS,facts)]:
        write_csv(name,cols,rows)
    totals,rows=summarize(projects,facts,MONTHS[-1])
    dump("outputs/summary.json",{"as_of":"2026-06","portfolio":totals,"projects":rows})
    write_csv("project_kpis.csv",list(rows[0]),[list(r.values()) for r in rows],"outputs")
    make_report(projects,periods,facts)
    # Independent aggregation using SQLite; output reconciliation table.
    conn=sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE progress(project_id TEXT,month TEXT,pv INT,ev INT,ac INT)")
    conn.executemany("INSERT INTO progress VALUES(?,?,?,?,?)",[(r[0],str(r[1]),*r[2:]) for r in facts])
    sums=conn.execute("SELECT SUM(pv), SUM(ev), SUM(ac) FROM progress").fetchone()
    assert sums==tuple(totals[k] for k in ("pv","ev","ac"))
    print(json.dumps(totals,indent=2))
if __name__=="__main__":main()
