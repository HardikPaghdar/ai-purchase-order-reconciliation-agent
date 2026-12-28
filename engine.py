"""Synthetic AP three-way matching, with candidate retrieval and human review."""
from common import required,result
from decimal import Decimal, InvalidOperation
import csv,io,re,math
from collections import Counter

REGISTRY={"DEMO-INV-099","DEMO-INV-100"}

def ref(d,key):
    value=required(d,key).upper()
    if not re.fullmatch(r"DEMO-[A-Z0-9-]{1,40}",value):
        raise ValueError(f"{key}: use a fictional DEMO reference")
    return value

def price(s):
    if not re.fullmatch(r"\d{1,8}(?:\.\d{1,2})?",s):
        raise ValueError("Unit price must be a non-negative amount, up to 2 decimals")
    return int(Decimal(s)*100)

def parse(value,price_required):
    lines={}
    for raw in csv.reader(io.StringIO(value),strict=True):
        if not raw or not any(x.strip() for x in raw): continue
        cells=[x.strip() for x in raw]
        if len(cells)!=(3 if price_required else 2): raise ValueError("Expected SKU,quantity,unit price (or SKU,quantity for receipt)")
        sku=cells[0].upper()
        if not re.fullmatch(r"[A-Z0-9_-]{2,24}",sku): raise ValueError("Invalid SKU")
        if sku in lines: raise ValueError("Duplicate line SKU: "+sku+"; consolidate lines first")
        if not cells[1].isdigit() or len(cells[1])>6 or not 1<=int(cells[1])<=100000:
            raise ValueError("Quantity must be a whole number from 1 to 100000")
        lines[sku]={"qty":int(cells[1]),"price":price(cells[2]) if price_required else None}
        if len(lines)>20: raise ValueError("At most 20 lines per document")
    if not lines: raise ValueError("At least one line required")
    return lines

def grams(s):
    s="^"+s+"$"
    return Counter(s[i:i+2] for i in range(len(s)-1))

def candidates(query,terms):
    """Local character-bigram TF-IDF retrieval. Candidate suggestions never authorize matching."""
    corpus=[grams(t) for t in terms];q=grams(query)
    vocabulary=set(q)|set().union(*(set(v) for v in corpus))
    idf={g:math.log((1+len(corpus))/(1+sum(g in v for v in corpus)))+1 for g in vocabulary}
    def scaled(v):return {g:n*idf[g] for g,n in v.items()}
    a=scaled(q);an=math.sqrt(sum(v*v for v in a.values()))
    scores=[]
    for t,v in zip(terms,corpus):
        b=scaled(v);bn=math.sqrt(sum(x*x for x in b.values()))
        score=sum(x*b.get(g,0) for g,x in a.items())/(an*bn) if an and bn else 0
        scores.append((t,score))
    return sorted(scores,key=lambda z:(-z[1],z[0]))

def usd(cents):
    return f"${Decimal(cents)/100:,.2f}"

def run(d,known_invoices=None):
    po_ref=ref(d,"po_ref");receipt_ref=ref(d,"receipt_po_ref");invoice_po_ref=ref(d,"invoice_po_ref");invoice_ref=ref(d,"invoice_ref")
    try:
        po=parse(required(d,"po_lines"),True)
        receipts=parse(required(d,"receipt_lines"),False)
        inv=parse(required(d,"invoice_lines"),True)
    except csv.Error as exc:
        raise ValueError("Malformed CSV line") from exc
    issues=[];rows=[];suggestions=[]
    if len({po_ref,receipt_ref,invoice_po_ref})!=1: issues.append("PO references do not match across documents")
    duplicate=invoice_ref in REGISTRY or invoice_ref in (known_invoices or set())
    if duplicate: issues.append("Duplicate invoice reference — approval blocked")
    for sku in sorted(set(po)|set(receipts)|set(inv)):
        p=po.get(sku);g=receipts.get(sku);i=inv.get(sku);line=[]
        if not p: line.append("SKU not on PO")
        if not g: line.append("No receipt")
        if not i: line.append("No invoice")
        if p and g and g["qty"]!=p["qty"]: line.append("Receipt quantity differs from PO")
        if p and i and i["qty"]!=p["qty"]: line.append("Invoice quantity differs from PO")
        if g and i and i["qty"]!=g["qty"]: line.append("Invoice quantity differs from receipt")
        if p and i and i["price"]!=p["price"]: line.append("Unit price differs")
        if i and not p:
            ranked=candidates(sku,sorted(po))
            if ranked and ranked[0][1]>=.25:
                term,score=ranked[0];suggestions.append([sku,term,f"{score:.2f}","Manual review only"])
        if line: issues.append(sku+": "+"; ".join(line))
        rows.append([sku,str(p["qty"]) if p else "—",str(g["qty"]) if g else "—",str(i["qty"]) if i else "—",
                     usd(p["price"]) if p else "—",usd(i["price"]) if i else "—","; ".join(line) if line else "Match"])
    po_total=sum(x["qty"]*x["price"] for x in po.values())
    inv_total=sum(x["qty"]*x["price"] for x in inv.values())
    ready=not issues
    status="Exact three-way match" if ready else ("Duplicate invoice blocked" if duplicate else "Exceptions detected")
    tasks=[{"title":issue,"owner":"AP exception reviewer","state":"Open"} for issue in issues]
    return result("Three-way reconciliation", "All strict checks match. A reviewer can record local approval; no payment can be made." if ready else "Resolve the exceptions manually. Approval is blocked; only a review escalation can be recorded.",
        [["PO total",usd(po_total)],["Invoice total",usd(inv_total)],["Exception count",str(len(issues))]],
        [["PO reference",po_ref],["Receipt PO reference",receipt_ref],["Invoice PO reference",invoice_po_ref],["Invoice reference",invoice_ref],["Invoice minus PO",usd(inv_total-po_total)],["Duplicate check","Duplicate reference" if duplicate else "Not found in demo registry or approved history"]],
        ["Validate documents","Match exact SKU, quantity and cents","Route approval or exceptions"],status,
        ["Record match approval"] if ready else ["Record exception escalation"],
        {"label":"exact matching + character TF-IDF retrieval","kind":"method","detail":"Similarity ranks candidate SKU corrections only; no fuzzy match can approve a document."},
        table={"title":"Line-level three-way comparison","headers":["SKU","PO qty","Received","Invoiced","PO / unit","Inv / unit","Result"],"rows":rows},
        suggestions={"title":"Suggested SKU candidates","headers":["Invoice SKU","Possible PO SKU","Similarity","Decision"],"rows":suggestions},
        tasks=tasks,invoice_ref=invoice_ref,match_ready=ready,duplicate=duplicate,issues=issues,po_total_cents=po_total,invoice_total_cents=inv_total)

def transition(r,action):
    if action=="Record match approval" and r["match_ready"]:
        r.update(status="Match approved (demo)",title="Match approval recorded",summary="The exact match was approved in local demo history. No payment or ERP update occurred.",actions=[])
    elif action=="Record exception escalation":
        r.update(status="Exceptions escalated (demo)",title="Exception review recorded",summary="An exception review was recorded locally. No payment or external action occurred.",actions=[])
        r["tasks"]=[dict(t,state="Escalated (demo)") for t in r["tasks"]]
    else: raise ValueError("Unsupported action")
    return r
