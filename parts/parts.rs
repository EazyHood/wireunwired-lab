//! A small, deterministic parts-list reader. No imports, files or network access.
use std::collections::BTreeMap;
use std::fmt::Write;
#[cfg(target_arch = "wasm32")]
mod scratch;

const ALIASES: [&[&str]; 4] = [
    &[
        "mpn",
        "manufacturerpartnumber",
        "manufacturerpartno",
        "manufacturerpn",
        "mfrpartnumber",
        "mfrpartno",
        "mfrpn",
        "mfgpartnumber",
        "mfgpartno",
        "mfgpn",
        "partnumber",
        "partno",
        "part",
        "pn",
        "manupartnumber",
        "manufacturerspartnumber",
        "manufacturernumber",
        "mfrpart",
        "mfgnumber",
        "mfrnumber",
        "manfpartnumber",
        "manufacturerpart",
        "mpnumber",
    ],
    &[
        "manufacturer",
        "manufacturers",
        "manufacturername",
        "manufacture",
        "mfr",
        "mfg",
        "mfgr",
        "manuf",
        "mfgname",
        "mfrname",
        "maker",
        "vendor",
        "brand",
        "manufacturercompany",
        "mfgcompany",
    ],
    &[
        "qty",
        "quantity",
        "count",
        "quantityperboard",
        "qtyperboard",
        "qtyperpcb",
        "qtyperassembly",
        "quantityperpcb",
        "qtyper",
        "qtyperunit",
        "bomqty",
        "totalquantity",
        "totalqty",
        "qnty",
        "qnt",
        "qtyea",
        "partcount",
        "numberofparts",
        "pieces",
        "pcs",
        "amount",
    ],
    &[
        "referencedesignators",
        "referencedesignator",
        "reference",
        "references",
        "refdes",
        "ref",
        "refs",
        "designators",
        "designator",
        "refdesignator",
        "refdesignators",
        "refdesignations",
        "refdeslist",
        "referencelist",
        "referencedes",
        "referencenumbers",
        "referenceids",
        "position",
        "componentreferences",
        "locations",
        "refdesignatorlist",
        "refslist",
        "designations",
        "refdesigs",
    ],
];

fn which(s: &str) -> Option<usize> {
    let code = s
        .chars()
        .filter(char::is_ascii_alphanumeric)
        .map(|k| k.to_ascii_lowercase())
        .collect::<String>();
    ALIASES
        .iter()
        .position(|group| group.contains(&code.as_str()))
}

// Quotes are meaningful at a field boundary. A pair inside quotes is a literal quote.
fn records(text: &str, delimiter: char, header_only: bool) -> Vec<Vec<String>> {
    let mut rows = Vec::new();
    let mut row = Vec::new();
    let mut field = String::new();
    let mut chars = text.chars().peekable();
    let mut quoted = false;
    let mut either = false;
    while let Some(c) = chars.next() {
        match c {
            '"' if quoted && chars.peek() == Some(&'"') => {
                chars.next();
                field.push('"');
            }
            '"' if quoted => quoted = false,
            '"' if field.trim().is_empty() => {
                quoted = true;
                either = true;
            }
            '\n' | '\r' if !quoted => {
                if c == '\r' && chars.peek() == Some(&'\n') {
                    chars.next();
                }
                if !row.is_empty() || !field.trim().is_empty() || either {
                    row.push(field.trim().to_owned());
                    rows.push(std::mem::take(&mut row));
                    if header_only {
                        return rows;
                    }
                }
                field.clear();
                either = false;
            }
            c if c == delimiter && !quoted => {
                row.push(field.trim().to_owned());
                field.clear();
            }
            _ => field.push(c),
        }
    }
    if !row.is_empty() || !field.trim().is_empty() || either {
        row.push(field.trim().to_owned());
        rows.push(row);
    }
    rows
}

fn sniff(text: &str) -> char {
    let mut best = (0, 0);
    let mut delim = ',';
    for c in [',', ';', '\t'] {
        let h = records(text, c, true);
        if let Some(row) = h.first() {
            let rank = (row.iter().filter(|s| which(s).is_some()).count(), row.len());
            if rank > best {
                best = rank;
                delim = c;
            }
        }
    }
    delim
}

fn valid_quantity(s: &str) -> bool {
    !s.is_empty() && s.bytes().all(|x| x.is_ascii_digit()) && s.bytes().any(|x| x != b'0')
}

fn report(text: &str) -> String {
    let text = text.trim_start_matches('\u{feff}');
    let rows = records(text, sniff(text), false);
    let mut out = format!(
        "{{\"row_count\":{},\"issues\":[",
        rows.len().saturating_sub(1)
    );
    let mut first = true;
    if let Some(header) = rows.first() {
        let mut idx = [None; 4];
        for (i, h) in header.iter().enumerate() {
            if let Some(slot) = which(h) {
                idx[slot].get_or_insert(i);
            }
        }
        let mut mpns = BTreeMap::<String, usize>::new();
        let mut refs = BTreeMap::<String, usize>::new();
        for (n, row) in rows.iter().enumerate().skip(1) {
            let id = n + 1;
            let mut issue = |severity: &str, code: &str, message: &str| {
                if !first {
                    out.push(',');
                }
                first = false;
                // All messages use constant text and integer counters only.
                write!(
                    out,
                    "{{\"row\":{},\"severity\":\"{}\",\"code\":\"{}\",\"message\":\"{}\"}}",
                    id, severity, code, message
                )
                .unwrap();
            };
            if row.len() != header.len() {
                issue(
                    "error",
                    "FIELD_COUNT_MISMATCH",
                    &format!("Expected {} cells, found {}.", header.len(), row.len()),
                );
                continue;
            }
            let cell = |pos: usize| idx[pos].map_or("", |k| row[k].as_str());
            let part = cell(0);
            if part.is_empty() {
                issue(
                    "error",
                    "MISSING_MPN",
                    "Provide a manufacturer part number.",
                );
            }
            if cell(1).is_empty() {
                issue(
                    "warning",
                    "MISSING_MANUFACTURER",
                    "Manufacturer is blank. Check the source line.",
                );
            }
            if !valid_quantity(cell(2)) {
                issue(
                    "error",
                    "INVALID_QUANTITY",
                    "Use a positive whole number of parts.",
                );
            }
            if !part.is_empty() {
                let start = *mpns.entry(part.to_ascii_uppercase()).or_insert(id);
                if start != id {
                    issue(
                        "warning",
                        "REPEATED_MPN",
                        &format!("Part also on row {}. Verify separate placements.", start),
                    );
                }
            }
            let mut collision = 0;
            let mut src = usize::MAX;
            for token in cell(3)
                .split(|c: char| c.is_whitespace() || matches!(c, ',' | ';' | '|'))
                .filter(|s| !s.is_empty())
            {
                use std::collections::btree_map::Entry;
                match refs.entry(token.to_ascii_uppercase()) {
                    Entry::Vacant(e) => {
                        e.insert(id);
                    }
                    Entry::Occupied(e) => {
                        collision += 1;
                        src = src.min(*e.get());
                    }
                }
            }
            if collision > 0 {
                issue(
                    "error",
                    "DUPLICATE_REFERENCE",
                    &format!(
                        "Repeated placements: {}. First recorded on row {}.",
                        collision, src
                    ),
                );
            }
        }
    }
    out.push_str("]}");
    out
}

#[cfg(not(target_arch = "wasm32"))]
fn main() {
    use std::io::Read;
    let mut data = String::new();
    std::io::stdin().read_to_string(&mut data).unwrap();
    println!("{}", report(&data));
}

#[cfg(target_arch = "wasm32")]
#[no_mangle]
pub extern "C" fn solve(input: usize, len: usize, output: usize, capacity: usize) -> i32 {
    scratch::reset();
    // The lower 80 KiB are reserved for host buffers. If a host provides
    // extra memory, buffers above the first two pages are acceptable too.
    let mem = scratch::host_limit();
    let fits = |offset: usize, size: usize| {
        let end = offset.saturating_add(size);
        end <= 80 * 1024 || (offset >= 131072 && end <= mem)
    };
    if !fits(input, len) || !fits(output, 0) {
        return 0;
    }
    let mut src = Vec::with_capacity(len);
    for at in input..input + len {
        let byte = unsafe { std::ptr::read_volatile(std::ptr::without_provenance::<u8>(at)) };
        src.push(byte);
    }
    let Ok(text) = std::str::from_utf8(&src) else {
        return 0;
    };
    let data = report(text);
    if data.len() > capacity || !fits(output, data.len()) {
        return 0;
    }
    for (at, b) in data.bytes().enumerate() {
        unsafe {
            std::ptr::write_volatile(std::ptr::without_provenance_mut::<u8>(output + at), b);
        }
    }
    data.len() as i32
}
