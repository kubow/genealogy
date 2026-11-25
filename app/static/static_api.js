// Read-only, in-browser stand-in for the Flask API, used by the static
// GitHub Pages build (window.GENEALOGY_STATIC is set by the builder).
//
// Every function here mirrors one in app/genealogy_core.py or
// app/flask_app.py with the same name in camelCase. When you change the
// graph-building logic in Python, change it here too;
// tests/test_static_api_parity.py compares both on the real data files.
(function () {
  "use strict";

  const DEFAULT_ANCESTOR_DEPTH = 2;
  const DEFAULT_DESCENDANT_DEPTH = 1;
  const ANCESTOR_SIDES = new Set(["both", "father", "mother", "patriline", "matriline"]);
  const REVIEW_PROVENANCES = new Set(["myheritage"]);
  const REVIEW_CONFIDENCES = new Set(["possible", "open"]);

  // --- Python semantics helpers -------------------------------------------
  // dict.get(key, default): the default applies only when the key is absent.
  const get = (obj, key, fallback = "") => (obj && Object.prototype.hasOwnProperty.call(obj, key) && obj[key] !== undefined && obj[key] !== null ? obj[key] : fallback);
  const words = (value) => String(value || "").trim().split(/\s+/).filter(Boolean);
  const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  const cmpTuple = (a, b) => {
    for (let i = 0; i < Math.min(a.length, b.length); i += 1) {
      const c = Array.isArray(a[i]) ? cmpTuple(a[i], b[i]) : cmp(a[i], b[i]);
      if (c) return c;
    }
    return a.length - b.length;
  };
  const sortBy = (items, key) => items.map((item, index) => [key(item), index, item]).sort((x, y) => cmpTuple(x[0], y[0]) || x[1] - y[1]).map((row) => row[2]);
  const pairKey = (left, right) => `${left}\u0000${right}`;
  const splitPair = (key) => key.split("\u0000");

  // --- Labels ---------------------------------------------------------------
  function surnameOf(person) {
    if (!person) return "";
    for (const key of ["married_surname", "birth_surname"]) {
      const value = String(get(person, key) || "").trim();
      if (value) return value;
    }
    const parts = words(get(person, "name"));
    return parts.length > 1 ? parts[parts.length - 1] : "";
  }

  function displayName(person, peopleById = null) {
    if (!person || !Object.keys(person).length) return "Unnamed person";
    const name = get(person, "name") || "Unnamed person";
    const birthSurname = String(get(person, "birth_surname") || "").trim();
    const marriedSurname = String(get(person, "married_surname") || "").trim();
    let parts = words(name);
    const lower = (value) => value.toLowerCase();

    if (get(person, "sex") === "M" && birthSurname) {
      if (parts.length <= 1) return !lower(name).includes(lower(birthSurname)) ? `${name} ${birthSurname}`.trim() : name;
      const given = parts.slice(0, -1).join(" ");
      const current = parts[parts.length - 1];
      if (lower(current) !== lower(birthSurname)) return `${given} ${birthSurname}`.trim();
      return name;
    }
    if (marriedSurname && birthSurname && lower(marriedSurname) !== lower(birthSurname)) {
      const given = parts.length > 1 ? parts.slice(0, -1).join(" ") : name.trim();
      return `${given} ${marriedSurname} (${birthSurname})`.trim();
    }
    if (birthSurname && !marriedSurname) {
      if (parts.length <= 1) return !lower(name).includes(lower(birthSurname)) ? `${name} (${birthSurname})` : name;
      const given = parts.slice(0, -1).join(" ");
      const current = parts[parts.length - 1];
      if (lower(current) !== lower(birthSurname)) return `${given} ${current} (${birthSurname})`;
      return name;
    }
    if (marriedSurname && !birthSurname) {
      const given = parts.length > 1 ? parts.slice(0, -1).join(" ") : name.trim();
      const current = parts.length > 1 ? parts[parts.length - 1] : "";
      if (lower(current) !== lower(marriedSurname)) return `${given} ${marriedSurname}`.trim();
      return name;
    }
    if (get(person, "sex") !== "F" || !peopleById) return name;
    const fatherSurname = surnameOf(peopleById[get(person, "father")] || {});
    if (!fatherSurname) return name;
    parts = words(name);
    if (parts.length < 2) return name;
    const current = parts[parts.length - 1];
    if (lower(current) === lower(fatherSurname)) return name;
    return `${parts.slice(0, -1).join(" ")} ${current} (${fatherSurname})`;
  }

  function personLabel(person, peopleById = null) {
    const name = displayName(person, peopleById);
    const birth = get(person, "birth_date") || "?";
    const death = get(person, "death_date");
    return `${name} (${death ? `${birth} - ${death}` : `b. ${birth}`})`;
  }

  function graphDatesLine(person) {
    if (!person) return "";
    const birth = String(get(person, "birth_date")).trim();
    const death = String(get(person, "death_date")).trim();
    if (birth && death) return `${birth}          ${death}`;
    return birth || death || "";
  }

  const birthSortKey = (person) => (person ? [String(get(person, "birth_date")).trim() ? 1 : 0, String(get(person, "birth_date")).trim(), get(person, "name")] : [0, "", ""]);
  const chronologicalSortKey = (person) => (person ? [String(get(person, "birth_date")).trim() || "9999", get(person, "name")] : ["9999", ""]);
  const birthOrderKey = (peopleById) => (pid) => [get(peopleById[pid] || {}, "birth_date", "9999"), get(peopleById[pid] || {}, "name")];

  function personNeedsReview(person) {
    return REVIEW_PROVENANCES.has(get(person, "provenance")) || REVIEW_CONFIDENCES.has(get(person, "confidence"));
  }

  // Sources were rewritten by the builder to files shipped with the site, or
  // blanked when the file was not available.
  const localFileAvailable = (value) => Boolean(value);

  function orderedPartnerIds(leftPid, rightPid, peopleById) {
    if (!leftPid || !rightPid) return [leftPid, rightPid];
    const left = peopleById[leftPid] || {};
    const right = peopleById[rightPid] || {};
    const leftSex = get(left, "sex");
    const rightSex = get(right, "sex");
    if (leftSex === "F" && rightSex === "M") return [rightPid, leftPid];
    if (leftSex === rightSex && cmpTuple(chronologicalSortKey(left), chronologicalSortKey(right)) > 0) return [rightPid, leftPid];
    return [leftPid, rightPid];
  }

  // --- Indexes --------------------------------------------------------------
  function loadIndexes(raw) {
    const db = { people: [...(raw.people || [])], events: [...(raw.events || [])], sources: [...(raw.sources || [])] };
    let people = [...db.people];
    const events = [...db.events];
    const sources = [...db.sources];
    const peopleById = {};
    for (const person of people) if (get(person, "id")) peopleById[person.id] = person;
    const sourcesById = {};
    for (const source of sources) if (get(source, "id")) sourcesById[source.id] = source;

    const childrenByParent = {};
    for (const person of people) {
      const childId = get(person, "id");
      for (const parentKey of ["father", "mother"]) {
        const parentId = get(person, parentKey);
        if (parentId && childId) (childrenByParent[parentId] ||= []).push(childId);
      }
    }
    const marriages = new Map();
    for (const event of events) {
      if (String(get(event, "event_type")).toLowerCase() !== "marriage") continue;
      const groomId = get(event, "groom_id");
      const brideId = get(event, "bride_id");
      if (groomId && brideId) {
        marriages.set(pairKey(groomId, brideId), event);
        marriages.set(pairKey(brideId, groomId), event);
      }
    }
    for (const parentId of Object.keys(childrenByParent)) childrenByParent[parentId] = sortBy(childrenByParent[parentId], birthOrderKey(peopleById));
    people = sortBy(people, (person) => [String(get(person, "name")).toLowerCase(), get(person, "birth_date")]);
    return { db, people, events, sources, peopleById, childrenByParent, marriages, sourcesById };
  }

  function childrenOfPair(peopleById, fatherId, motherId) {
    const children = Object.entries(peopleById).filter(([, person]) => get(person, "father") === fatherId && get(person, "mother") === motherId).map(([id]) => id);
    return sortBy(children, birthOrderKey(peopleById));
  }

  function partnerGroups(personId, peopleById, childrenByParent, marriages) {
    const grouped = new Map();
    for (const childId of childrenByParent[personId] || []) {
      const child = peopleById[childId] || {};
      const key = get(child, "father") === personId ? get(child, "mother") : get(child, "father");
      if (!grouped.has(key)) grouped.set(key, []);
      grouped.get(key).push(childId);
    }
    const spouseIds = new Set(grouped.keys());
    for (const key of marriages.keys()) {
      const [left, right] = splitPair(key);
      if (left === personId && right) spouseIds.add(right);
    }
    const groups = [...spouseIds].map((spouseId) => [spouseId, sortBy(grouped.get(spouseId) || [], birthOrderKey(peopleById)), marriages.get(pairKey(personId, spouseId)) || null]);
    return sortBy(groups, ([spouseId, childIds, marriage]) => [
      marriage ? get(marriage, "date") : "",
      childIds.length ? get(peopleById[childIds[0]] || {}, "birth_date", "9999") : "9999",
      chronologicalSortKey(peopleById[spouseId]),
    ]);
  }

  function shortestPath(start, target, edges) {
    if (!start || !target) return [];
    if (start === target) return [start];
    const adjacency = new Map();
    const link = (a, b) => { if (!adjacency.has(a)) adjacency.set(a, new Set()); adjacency.get(a).add(b); };
    for (const [left, right] of edges) { link(left, right); link(right, left); }
    const queue = [[start, [start]]];
    const seen = new Set([start]);
    while (queue.length) {
      const [node, path] = queue.shift();
      for (const neighbor of adjacency.get(node) || []) {
        if (seen.has(neighbor)) continue;
        const nextPath = [...path, neighbor];
        if (neighbor === target) return nextPath;
        seen.add(neighbor);
        queue.push([neighbor, nextPath]);
      }
    }
    return [];
  }

  function collectDescendants(rootId, childrenByParent) {
    const descendants = new Set();
    const queue = [...(childrenByParent[rootId] || [])];
    while (queue.length) {
      const current = queue.shift();
      if (descendants.has(current)) continue;
      descendants.add(current);
      queue.push(...(childrenByParent[current] || []));
    }
    return descendants;
  }

  function branchChoices(personId, peopleById, childrenByParent) {
    const choices = [];
    for (const childId of childrenByParent[personId] || []) {
      const members = [childId, ...collectDescendants(childId, childrenByParent)];
      let youngestId = members[0];
      for (const pid of members) if (cmpTuple(birthSortKey(peopleById[pid]), birthSortKey(peopleById[youngestId])) > 0) youngestId = pid;
      const root = peopleById[childId];
      const youngest = peopleById[youngestId];
      if (!root || !youngest) continue;
      choices.push({ root_id: childId, target_id: youngestId, label: `${get(root, "name", "Unnamed branch")} -> youngest: ${personLabel(youngest)}` });
    }
    return sortBy(choices, (item) => [item.label.toLowerCase()]);
  }

  // --- Graph builders -------------------------------------------------------
  function graphBuilder(focusId, peopleById, withPath) {
    const nodeDefs = new Map();
    let layoutOrder = 0;
    const next = () => (layoutOrder += 1);
    return {
      nodeDefs,
      addPerson(pid) {
        const person = peopleById[pid];
        if (!person || nodeDefs.has(`person:${pid}`)) return;
        const data = {
          id: `person:${pid}`, kind: "person", person_id: pid, label: displayName(person, peopleById), dates: graphDatesLine(person), meta: "",
          sex: get(person, "sex"), father_id: get(person, "father"), mother_id: get(person, "mother"), confidence: get(person, "confidence"),
          selected: pid === focusId ? "true" : "false",
        };
        if (withPath) data.path = "false";
        data.layout_order = next();
        nodeDefs.set(`person:${pid}`, { data });
      },
      addFamily(familyId, label = "", eventId = "") {
        const key = `family:${familyId}`;
        if (!nodeDefs.has(key)) {
          const data = { id: key, kind: "family", label, event_id: eventId };
          if (withPath) data.path = "false";
          data.layout_order = next();
          nodeDefs.set(key, { data });
        }
        return key;
      },
    };
  }

  const sortedPairs = (set) => [...set].map(splitPair).sort((a, b) => cmpTuple(a, b));

  function buildFamilyGraphElements(personId, peopleById, childrenByParent, marriages, ancestorDepth, descendantDepth, options = {}) {
    const { branchTargetId = "", branchOnly = false, ancestorSide = "both", ancestorSiblings = false } = options;
    const builder = graphBuilder(personId, peopleById, false);
    const { nodeDefs } = builder;
    const edgeDefs = new Set();
    const orderEdges = new Set();
    const addEdge = (left, right) => edgeDefs.add(pairKey(left, right));
    const addPartnerOrder = (leftPid, rightPid) => {
      if (!leftPid || !rightPid) return;
      const [left, right] = orderedPartnerIds(leftPid, rightPid, peopleById);
      orderEdges.add(pairKey(`person:${left}`, `person:${right}`));
    };

    const walkAncestors = (targetId, depth, includeSiblings, side) => {
      const person = peopleById[targetId];
      if (!person) return;
      builder.addPerson(targetId);
      if (depth <= 0) return;
      const fatherId = get(person, "father");
      const motherId = get(person, "mother");
      if (!fatherId && !motherId) return;
      const familyKey = builder.addFamily(`anc_${targetId}`);
      if (fatherId) { builder.addPerson(fatherId); addEdge(`person:${fatherId}`, familyKey); }
      if (motherId) { builder.addPerson(motherId); addEdge(`person:${motherId}`, familyKey); }
      if (fatherId && motherId) addPartnerOrder(fatherId, motherId);
      let childIds = [targetId];
      if (includeSiblings && fatherId && motherId) {
        const siblings = childrenOfPair(peopleById, fatherId, motherId);
        childIds = siblings.length ? siblings : [targetId];
      }
      for (const childId of childIds) { builder.addPerson(childId); addEdge(familyKey, `person:${childId}`); }
      const followFather = ["both", "father", "patriline"].includes(side);
      const followMother = ["both", "mother", "matriline"].includes(side);
      const nextSide = side === "father" || side === "mother" ? "both" : side;
      if (fatherId && followFather) walkAncestors(fatherId, depth - 1, ancestorSiblings, nextSide);
      if (motherId && followMother) walkAncestors(motherId, depth - 1, ancestorSiblings, nextSide);
    };

    const walkDescendants = (targetId, depth) => {
      if (depth <= 0 || !peopleById[targetId]) return;
      builder.addPerson(targetId);
      for (const [spouseId, childIds, marriage] of partnerGroups(targetId, peopleById, childrenByParent, marriages)) {
        const familyKey = builder.addFamily(`desc_${targetId}_${spouseId || "unknown"}`, get(marriage || {}, "date"), get(marriage || {}, "id"));
        addEdge(`person:${targetId}`, familyKey);
        if (spouseId) {
          builder.addPerson(spouseId);
          addEdge(`person:${spouseId}`, familyKey);
          addPartnerOrder(targetId, spouseId);
        }
        for (const childId of childIds) {
          builder.addPerson(childId);
          addEdge(familyKey, `person:${childId}`);
          walkDescendants(childId, depth - 1);
        }
      }
    };

    walkAncestors(personId, ancestorDepth, true, ANCESTOR_SIDES.has(ancestorSide) ? ancestorSide : "both");
    walkDescendants(personId, descendantDepth);

    let pathNodes = new Set();
    const pathEdges = new Set();
    let branchFound = false;
    const targetKey = branchTargetId ? `person:${branchTargetId}` : "";
    if (targetKey && nodeDefs.has(targetKey)) {
      const path = shortestPath(`person:${personId}`, targetKey, [...edgeDefs].map(splitPair));
      if (path.length) {
        branchFound = true;
        pathNodes = new Set(path);
        for (let i = 0; i < path.length - 1; i += 1) {
          pathEdges.add(pairKey(path[i], path[i + 1]));
          pathEdges.add(pairKey(path[i + 1], path[i]));
        }
      }
    }
    for (const [rawId, node] of nodeDefs) node.data.path = pathNodes.has(rawId) ? "true" : "false";

    let visibleNodes = nodeDefs;
    let visibleEdges = edgeDefs;
    let visibleOrder = orderEdges;
    if (branchOnly && pathNodes.size) {
      visibleNodes = new Map([...nodeDefs].filter(([rawId]) => pathNodes.has(rawId)));
      const onPath = (key) => splitPair(key).every((id) => pathNodes.has(id));
      visibleEdges = new Set([...edgeDefs].filter(onPath));
      visibleOrder = new Set([...orderEdges].filter(onPath));
    }
    const elements = [...visibleNodes.values()];
    for (const [left, right] of sortedPairs(visibleEdges)) {
      if (!visibleNodes.has(left) || !visibleNodes.has(right)) continue;
      elements.push({ data: { id: `edge:${left}->${right}`, source: left, target: right, path: pathEdges.has(pairKey(left, right)) ? "true" : "false" } });
    }
    for (const [left, right] of sortedPairs(visibleOrder)) {
      if (!visibleNodes.has(left) || !visibleNodes.has(right)) continue;
      elements.push({ data: { id: `order:${left}->${right}`, source: left, target: right, path: "false", kind: "order" } });
    }
    return [elements, branchFound];
  }

  function buildAllGraphElements(focusId, peopleById, childrenByParent, marriages) {
    const builder = graphBuilder(focusId, peopleById, true);
    const { nodeDefs } = builder;
    const edgeDefs = new Set();
    const orderEdges = new Set();
    const addPartnerOrder = (leftPid, rightPid) => {
      if (!leftPid || !rightPid) return;
      const [left, right] = orderedPartnerIds(leftPid, rightPid, peopleById);
      orderEdges.add(pairKey(`person:${left}`, `person:${right}`));
    };

    const pairChildren = new Map();
    const singleParentChildren = new Map();
    for (const [childId, person] of Object.entries(peopleById)) {
      const fatherId = get(person, "father");
      const motherId = get(person, "mother");
      if (fatherId && motherId) {
        const key = pairKey(fatherId, motherId);
        if (!pairChildren.has(key)) pairChildren.set(key, []);
        pairChildren.get(key).push(childId);
      } else if (fatherId || motherId) {
        const key = fatherId || motherId;
        if (!singleParentChildren.has(key)) singleParentChildren.set(key, []);
        singleParentChildren.get(key).push(childId);
      }
    }

    const processed = new Set();
    for (const [key, marriage] of marriages) {
      const pair = splitPair(key).sort(cmp);
      const sortedKey = pairKey(...pair);
      if (processed.has(sortedKey)) continue;
      processed.add(sortedKey);
      builder.addPerson(pair[0]);
      builder.addPerson(pair[1]);
      const familyKey = builder.addFamily(`all_${pair[0]}_${pair[1]}`, get(marriage, "date"), get(marriage, "id"));
      edgeDefs.add(pairKey(`person:${pair[0]}`, familyKey));
      edgeDefs.add(pairKey(`person:${pair[1]}`, familyKey));
      addPartnerOrder(pair[0], pair[1]);
      for (const childId of [...(pairChildren.get(pairKey(pair[0], pair[1])) || []), ...(pairChildren.get(pairKey(pair[1], pair[0])) || [])]) {
        builder.addPerson(childId);
        edgeDefs.add(pairKey(familyKey, `person:${childId}`));
      }
    }
    for (const [key, childIds] of pairChildren) {
      const [fatherId, motherId] = splitPair(key);
      const pair = [fatherId, motherId].sort(cmp);
      const sortedKey = pairKey(...pair);
      if (processed.has(sortedKey)) continue;
      processed.add(sortedKey);
      builder.addPerson(fatherId);
      builder.addPerson(motherId);
      const familyKey = builder.addFamily(`all_${pair[0]}_${pair[1]}`);
      edgeDefs.add(pairKey(`person:${fatherId}`, familyKey));
      edgeDefs.add(pairKey(`person:${motherId}`, familyKey));
      addPartnerOrder(fatherId, motherId);
      for (const childId of childIds) {
        builder.addPerson(childId);
        edgeDefs.add(pairKey(familyKey, `person:${childId}`));
      }
    }
    for (const [parentId, childIds] of singleParentChildren) {
      if (!peopleById[parentId]) continue;
      builder.addPerson(parentId);
      const familyKey = builder.addFamily(`all_${parentId}_unknown`);
      edgeDefs.add(pairKey(`person:${parentId}`, familyKey));
      for (const childId of childIds) {
        builder.addPerson(childId);
        edgeDefs.add(pairKey(familyKey, `person:${childId}`));
      }
    }
    if (focusId && !nodeDefs.has(`person:${focusId}`)) builder.addPerson(focusId);

    const elements = [...nodeDefs.values()];
    for (const [left, right] of sortedPairs(edgeDefs)) {
      if (!nodeDefs.has(left) || !nodeDefs.has(right)) continue;
      elements.push({ data: { id: `edge:${left}->${right}`, source: left, target: right, path: "false" } });
    }
    for (const [left, right] of sortedPairs(orderEdges)) {
      if (!nodeDefs.has(left) || !nodeDefs.has(right)) continue;
      elements.push({ data: { id: `order:${left}->${right}`, source: left, target: right, path: "false", kind: "order" } });
    }
    return elements;
  }

  function buildTraceGraphElements(focusId, targetId, peopleById, childrenByParent, marriages, traceOnly = false) {
    const elements = buildAllGraphElements(focusId, peopleById, childrenByParent, marriages);
    const edges = elements.filter((el) => "source" in el.data && el.data.kind !== "order").map((el) => [el.data.source, el.data.target]);
    const path = shortestPath(`person:${focusId}`, `person:${targetId}`, edges);
    if (!path.length) return [elements, false];
    const pathNodes = new Set(path);
    const pathEdges = new Set();
    for (let i = 0; i < path.length - 1; i += 1) {
      pathEdges.add(pairKey(path[i], path[i + 1]));
      pathEdges.add(pairKey(path[i + 1], path[i]));
    }
    const marked = [];
    for (const element of elements) {
      const data = element.data;
      if ("source" in data) {
        if (traceOnly && (!pathNodes.has(data.source) || !pathNodes.has(data.target))) continue;
        marked.push({ ...element, data: { ...data, path: pathEdges.has(pairKey(data.source, data.target)) ? "true" : "false" } });
      } else {
        if (traceOnly && !pathNodes.has(data.id)) continue;
        marked.push({ ...element, data: { ...data, path: pathNodes.has(data.id) ? "true" : "false" } });
      }
    }
    return [marked, true];
  }

  function buildCoupleAncestorElements(focusId, peopleById, childrenByParent, marriages) {
    let partnerId = "";
    for (const key of marriages.keys()) {
      const [left, right] = splitPair(key);
      if (left === focusId && peopleById[right]) { partnerId = right; break; }
    }
    const roots = [focusId, partnerId].filter(Boolean);
    const people = new Set(roots);
    const generation = {};
    for (const id of roots) generation[id] = 0;
    const queue = [...roots];
    while (queue.length) {
      const person = peopleById[queue.shift()] || {};
      for (const parentId of [get(person, "father"), get(person, "mother")]) {
        if (parentId && peopleById[parentId] && !people.has(parentId)) {
          people.add(parentId);
          generation[parentId] = generation[get(person, "id", focusId)] + 1;
          queue.push(parentId);
        }
      }
    }
    const all = buildAllGraphElements(focusId, peopleById, childrenByParent, marriages);
    const nodes = all.filter((item) => !("source" in item.data));
    const edges = all.filter((item) => "source" in item.data);
    const included = new Set([...people].map((id) => `person:${id}`));
    for (const family of nodes) {
      if (family.data.kind !== "family") continue;
      const familyId = family.data.id;
      const incoming = new Set(edges.filter((e) => e.data.target === familyId).map((e) => e.data.source));
      const outgoing = edges.filter((e) => e.data.source === familyId).map((e) => e.data.target);
      const coupleUnion = partnerId ? incoming.has(`person:${focusId}`) && incoming.has(`person:${partnerId}`) : false;
      if (outgoing.some((id) => included.has(id)) || coupleUnion) included.add(familyId);
    }
    const familyGeneration = {};
    for (const familyId of included) {
      if (!familyId.startsWith("family:")) continue;
      const levels = edges
        .filter((e) => e.data.source === familyId && e.data.target.startsWith("person:"))
        .map((e) => e.data.target.slice("person:".length))
        .filter((childId) => childId in generation)
        .map((childId) => generation[childId]);
      familyGeneration[familyId] = levels.length ? Math.min(...levels) + 0.5 : 0.25;
    }
    const focusKeys = new Set([`person:${focusId}`, `person:${partnerId}`]);
    const result = [];
    for (const item of all) {
      const data = item.data;
      if ("source" in data) {
        if (!included.has(data.source) || !included.has(data.target)) continue;
      } else if (!included.has(data.id)) continue;
      const personId = get(data, "person_id");
      const level = personId in generation ? generation[personId] : get(familyGeneration, get(data, "id"), 0);
      result.push({ ...item, data: { ...data, ancestry_level: level, path: focusKeys.has(get(data, "id")) ? "true" : get(data, "path", "false") } });
    }
    return [result, partnerId];
  }

  // --- Detail payloads ------------------------------------------------------
  const involves = (event, personId) => [get(event, "person_id"), get(event, "groom_id"), get(event, "bride_id")].includes(personId);
  const sourceSummary = (sourceId, source) => ({
    id: sourceId,
    title: get(source, "title", sourceId),
    type: get(source, "type"),
    date: get(source, "date"),
    archive_url: get(source, "archive_url"),
    local_image: get(source, "local_image"),
    local_image_available: localFileAvailable(get(source, "local_image")),
    priority: get(source, "priority"),
  });

  function personSources(personId, events, sourcesById) {
    const directIds = [];
    const personEvents = [];
    for (const event of events) {
      if (!involves(event, personId)) continue;
      personEvents.push(event);
      for (const sourceId of get(event, "source_ids", []) || []) if (sourceId && !directIds.includes(sourceId)) directIds.push(sourceId);
    }
    return directIds.map((sourceId) => {
      const source = sourcesById[sourceId] || {};
      return {
        id: sourceId,
        title: get(source, "title"),
        type: get(source, "type"),
        date: get(source, "date"),
        archive_url: get(source, "archive_url"),
        local_image: get(source, "local_image"),
        local_image_available: localFileAvailable(get(source, "local_image")),
        priority: get(source, "priority"),
        linked_events: personEvents
          .filter((event) => (get(event, "source_ids", []) || []).includes(sourceId))
          .map((event) => ({ id: get(event, "id"), type: get(event, "event_type"), date: get(event, "date"), place: get(event, "place") })),
      };
    });
  }

  function personRelations(personId, peopleById, childrenByParent, marriages) {
    const person = peopleById[personId] || {};
    const fatherId = get(person, "father");
    const motherId = get(person, "mother");
    const children = (childrenByParent[personId] || []).filter((id) => peopleById[id]).map((id) => peopleById[id]);
    const partners = [];
    const seen = new Set();
    for (const [spouseId, childIds, marriage] of partnerGroups(personId, peopleById, childrenByParent, marriages)) {
      if (!spouseId || seen.has(spouseId) || !peopleById[spouseId]) continue;
      seen.add(spouseId);
      partners.push({
        id: spouseId,
        label: personLabel(peopleById[spouseId]),
        children_count: childIds.length,
        marriage_date: get(marriage || {}, "date"),
        marriage_event_id: get(marriage || {}, "id"),
      });
    }
    return {
      father: peopleById[fatherId] ? { id: fatherId, label: personLabel(peopleById[fatherId]) } : null,
      mother: peopleById[motherId] ? { id: motherId, label: personLabel(peopleById[motherId]) } : null,
      children: children.map((child) => ({ id: child.id, label: personLabel(child) })),
      partners,
    };
  }

  function personEvents(personId, events, peopleById, sourcesById) {
    const rows = [];
    for (const event of events) {
      if (!involves(event, personId)) continue;
      const related = [];
      for (const key of ["person_id", "groom_id", "bride_id"]) {
        const relatedId = get(event, key);
        if (!relatedId || relatedId === personId || !peopleById[relatedId]) continue;
        related.push({ id: relatedId, label: personLabel(peopleById[relatedId]) });
      }
      rows.push({
        id: get(event, "id"),
        type: get(event, "event_type"),
        date: get(event, "date"),
        place: get(event, "place"),
        confidence: get(event, "confidence"),
        provenance: get(event, "provenance"),
        notes: get(event, "notes"),
        related_people: related,
        sources: (get(event, "source_ids", []) || []).map((sourceId) => sourceSummary(sourceId, sourcesById[sourceId] || {})),
      });
    }
    return sortBy(rows, (row) => [row.date || "9999", row.type]);
  }

  function linkedEventSummaries(events, peopleById, sourcesById) {
    const rows = [];
    for (const event of events) {
      const sourceIds = (get(event, "source_ids", []) || []).filter(Boolean);
      if (!sourceIds.length) continue;
      const linkedPeople = [];
      for (const key of ["person_id", "groom_id", "bride_id"]) {
        const relatedId = get(event, key);
        if (!relatedId) continue;
        const label = peopleById[relatedId] ? personLabel(peopleById[relatedId]) : relatedId;
        if (!linkedPeople.includes(label)) linkedPeople.push(label);
      }
      rows.push({
        id: get(event, "id"),
        label: [get(event, "event_type"), get(event, "date"), get(event, "place")].filter(Boolean).join(" | ") || get(event, "id"),
        event_type: get(event, "event_type"),
        date: get(event, "date"),
        place: get(event, "place"),
        confidence: get(event, "confidence"),
        provenance: get(event, "provenance"),
        linked_people: linkedPeople,
        source_ids: sourceIds,
        source_titles: sourceIds.map((sourceId) => get(sourcesById[sourceId] || {}, "title", sourceId) || sourceId),
        source_count: sourceIds.length,
      });
    }
    return sortBy(rows, (row) => [row.date || "9999", row.event_type, row.id]);
  }

  function eventDetailPayload(eventId, events, allPeople, allSources, peopleById, sourcesById) {
    const event = events.find((item) => get(item, "id") === eventId);
    if (!event) return null;
    const people = [];
    for (const [key, role] of [["person_id", "Person"], ["groom_id", "Groom"], ["bride_id", "Bride"]]) {
      const relatedId = get(event, key);
      if (!relatedId) continue;
      people.push({ role, id: relatedId, label: peopleById[relatedId] ? personLabel(peopleById[relatedId]) : relatedId });
    }
    return {
      event,
      people,
      sources: (get(event, "source_ids", []) || []).map((sourceId) => sourceSummary(sourceId, sourcesById[sourceId] || {})),
      person_options: [{ id: "", label: "None" }, ...allPeople.map((person) => ({ id: get(person, "id"), label: personLabel(person) }))],
      source_options: allSources.map((source) => ({ id: get(source, "id"), label: get(source, "title", get(source, "id")) })),
      raw_json: event,
    };
  }

  function personEventOptions(personId, events) {
    const options = events
      .filter((event) => involves(event, personId))
      .map((event) => ({ id: get(event, "id"), label: [get(event, "event_type"), get(event, "date"), get(event, "place")].filter(Boolean).join(" | ") || get(event, "id") }));
    options.push(
      { id: "__new_birth__", label: "Create Birth/Baptism event" },
      { id: "__new_death__", label: "Create Death event" },
      { id: "__new_research__", label: "Create Research task" },
    );
    return options;
  }

  function personDetailPayload(personId, idx) {
    const person = idx.peopleById[personId] || {};
    const exists = Object.keys(person).length > 0;
    const factSources = {};
    for (const fact of get(person, "facts", []) || []) {
      if (fact && typeof fact === "object" && idx.sourcesById[fact.source_id]) {
        const source = idx.sourcesById[fact.source_id];
        factSources[fact.source_id] = { title: get(source, "title"), archive_url: get(source, "archive_url") };
      }
    }
    return {
      person,
      parent_options: [{ id: "", label: "Unknown" }, ...idx.people.map((p) => ({ id: p.id, label: personLabel(p) }))],
      relations: personRelations(personId, idx.peopleById, idx.childrenByParent, idx.marriages),
      events: personEvents(personId, idx.events, idx.peopleById, idx.sourcesById),
      event_options: personEventOptions(personId, idx.events),
      sources: personSources(personId, idx.events, idx.sourcesById),
      fact_sources: factSources,
      // Duplicate matching needs the Python matcher; the static site is
      // read-only, so there is nothing to act on anyway.
      review: { needs_review: exists && personNeedsReview(person), suggested_matches: [] },
    };
  }

  function preferredFocusId(db, people) {
    const preferred = db.people.find((p) => get(p, "name") && get(p, "confidence") === "confirmed" && ["primary", "manual"].includes(get(p, "provenance")));
    if (preferred) return get(preferred, "id");
    const named = people.find((p) => get(p, "name"));
    return named ? get(named, "id") : people.length ? get(people[0], "id") : "";
  }

  // --- Routes ---------------------------------------------------------------
  const config = window.GENEALOGY_STATIC || {};
  const dataFiles = config.dataFiles || ["genealogy.json"];
  const cache = new Map();

  function resolveDataFile(requested) {
    return dataFiles.includes(requested) ? requested : dataFiles[0];
  }

  async function indexesFor(file) {
    if (!cache.has(file)) {
      cache.set(file, fetch(`./data/${encodeURIComponent(file)}`).then((response) => {
        if (!response.ok) throw new Error(`Could not load ${file}`);
        return response.json();
      }).then(loadIndexes));
    }
    return cache.get(file);
  }

  function boundedInt(params, name, fallback, low, high) {
    const raw = params.get(name);
    if (raw === null) return fallback;
    const value = Number(raw);
    if (!Number.isInteger(value)) return fallback;
    return Math.max(low, Math.min(high, value));
  }

  const ok = (payload) => ({ response: { ok: true, status: 200 }, payload });
  const fail = (status, error) => ({ response: { ok: false, status }, payload: { error } });

  async function handle(url, options = {}) {
    const method = String(options.method || "GET").toUpperCase();
    if (method !== "GET") return fail(405, "This is a read-only copy of the family archive.");
    const params = url.searchParams;
    const file = resolveDataFile(params.get("data") || dataFiles[0]);
    const idx = await indexesFor(file);
    const path = url.pathname.replace(/^.*?\/api\//, "/api/");
    let match;

    if (path === "/api/bootstrap") {
      const linkedEvents = linkedEventSummaries(idx.events, idx.peopleById, idx.sourcesById);
      return ok({
        people: idx.people.map((person) => ({
          id: person.id,
          label: personLabel(person, idx.peopleById),
          name: get(person, "name"),
          search_name: [get(person, "name"), get(person, "birth_surname"), get(person, "married_surname"), displayName(person, idx.peopleById), get(person, "birth_place"), get(person, "death_place")].filter(Boolean).join(" "),
          needs_review: personNeedsReview(person),
          provenance: get(person, "provenance"),
          confidence: get(person, "confidence"),
        })),
        default_focus_id: preferredFocusId(idx.db, idx.people),
        review_total: idx.people.filter(personNeedsReview).length,
        linked_events: linkedEvents,
        default_event_id: linkedEvents.length ? linkedEvents[0].id : "",
        data_files: dataFiles,
        active_data_file: file,
      });
    }

    if (path === "/api/graph") {
      const focusId = params.get("focus_id") || (params.has("focus_id") ? "" : preferredFocusId(idx.db, idx.people));
      const branchTargetId = params.get("branch_target_id") || "";
      const traceTargetId = params.get("trace_target_id") || "";
      const viewMode = params.get("view_mode") || "tree";
      const branchOnly = (params.get("branch_only") || "false").toLowerCase() === "true";
      const displayAll = (params.get("display_all") || "false").toLowerCase() === "true";
      const branchOptions = displayAll || !focusId ? [] : branchChoices(focusId, idx.peopleById, idx.childrenByParent);
      let elements;
      let branchFound;
      let partnerId = "";
      if (viewMode === "couple-star" || viewMode === "two-way-fan") {
        [elements, partnerId] = buildCoupleAncestorElements(focusId, idx.peopleById, idx.childrenByParent, idx.marriages);
        branchFound = true;
      } else if (traceTargetId) {
        [elements, branchFound] = buildTraceGraphElements(focusId, traceTargetId, idx.peopleById, idx.childrenByParent, idx.marriages, branchOnly);
      } else if (displayAll) {
        elements = buildAllGraphElements(focusId, idx.peopleById, idx.childrenByParent, idx.marriages);
        branchFound = false;
      } else {
        const ancestorDepth = boundedInt(params, "ancestor_depth", DEFAULT_ANCESTOR_DEPTH, 0, 12);
        const descendantDepth = branchTargetId ? 99 : boundedInt(params, "descendant_depth", DEFAULT_DESCENDANT_DEPTH, 0, 12);
        [elements, branchFound] = buildFamilyGraphElements(focusId, idx.peopleById, idx.childrenByParent, idx.marriages, ancestorDepth, descendantDepth, {
          branchTargetId,
          branchOnly,
          ancestorSide: params.get("ancestor_side") || "both",
          ancestorSiblings: (params.get("ancestor_siblings") || "false").toLowerCase() === "true",
        });
      }
      return ok({
        elements,
        branch_options: branchOptions,
        branch_found: branchFound,
        display_all: displayAll,
        focus_person: personDetailPayload(focusId, idx),
        view_partner_id: partnerId,
      });
    }

    if ((match = path.match(/^\/api\/person\/([^/]+)$/))) return ok(personDetailPayload(decodeURIComponent(match[1]), idx));

    if ((match = path.match(/^\/api\/event\/([^/]+)$/))) {
      const payload = eventDetailPayload(decodeURIComponent(match[1]), idx.events, idx.people, idx.sources, idx.peopleById, idx.sourcesById);
      return payload ? ok(payload) : fail(404, "Event not found");
    }

    if ((match = path.match(/^\/api\/couple\/([^/]+)$/))) {
      const event = idx.events.find((item) => get(item, "id") === decodeURIComponent(match[1]));
      if (!event) return fail(404, "Event not found");
      const groomId = get(event, "groom_id");
      const brideId = get(event, "bride_id");
      return ok({
        event,
        groom: groomId ? personDetailPayload(groomId, idx) : null,
        bride: brideId ? personDetailPayload(brideId, idx) : null,
        sources: (get(event, "source_ids", []) || []).map((sourceId) => sourceSummary(sourceId, idx.sourcesById[sourceId] || {})),
      });
    }

    return fail(404, "Not available in the read-only copy.");
  }

  window.GenealogyStaticApi = {
    handle,
    // Exposed for the parity test.
    _internals: { loadIndexes, buildFamilyGraphElements, buildAllGraphElements, buildTraceGraphElements, buildCoupleAncestorElements, branchChoices, personDetailPayload, displayName, personLabel },
  };
})();
