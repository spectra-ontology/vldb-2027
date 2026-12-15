# Matched checks on archived Opus submissions

This is a follow-up to the original 25-question insertion study. The unit is an original first submission, identified by language, WG, run A–J and question. Use every Table 9 submission exact under meeting identity on the 481 decision questions. Keep the original query, question identifier and anchor. Build separate small instances for each anchor with the same links, identifiers, codes and target releases in SQLite and Neo4j. Each instance has a single eligible CR with one whole-document agreement. Require success on this instance before attributing a failure to an added record. Report any exclusions and the denominators by language and family.

* Add a second verified decision with code `endorsed`. In one copy it covers part of the document and must be excluded. In another it covers the whole document and must be returned. Keep the resolution marker fixed. Compare row sets on both copies.
* For clause history add a second CR linked to the same section with a different target release. Exclude it. In a matching-release copy include it. This compares the CR target release with the section release.
* For revision chains add another qualifying direct successor. Require both successors.

Check reference answers independently using both SQL link directions and Cypher. A query execution error stops the check. Use isolated instances and the original response bytes. These are controlled tests of named conditions on small records, with synthetic identifiers for non-anchors. Repetitions share questions and sessions. The check estimates no production error rate.


## Additional controls

The follow-up also tests an endorsement with whole-document scope and pending verification. Only the verified copy qualifies. This changes verification alone and deliberately uses a combination outside the observed records. In the property graph, a resolution can carry a document-entry marker independently of the decision's scope. In a second pair, leave this marker absent on the new resolution. SQLite projects only the resolution ID and meeting link, so the SQL comparison stays the same.

In the main revision case, the successor number is fixed within each WG and can sort before the starting number. After inspecting the baseline mismatches we added a sensitivity check on every eligible Cypher revision query using a higher successor number, with and without a subdocument endorsement. Keep both series separate. All cases use synthetic records that exercise individual predicates. The marker and numbering checks are post hoc.
