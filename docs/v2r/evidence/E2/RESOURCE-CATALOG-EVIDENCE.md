# E2 #104 · resource catalog and local matching evidence

## Source metadata

The table records editorial source metadata checked against the listed primary publisher/author/documentation pages. It is **not** a browser/service-side availability check receipt; all links are initially unverified in the product until the user explicitly checks them. No primary-source content is copied into the application; it provides metadata and links only.

| Catalog IDs | Actual source and selected anchor |
|---|---|
| csapp3e-cache-address, csapp3e-memory-hierarchy, csapp3e-spatial-locality, csapp3e-matrix-locality, csapp3e-vm-address-translation | [CS:APP 3e authors’ official figures](https://csapp.cs.cmu.edu/3e/figures.html): Ch. 6 figure 6.25 physical-address diagram, 6.21 hierarchy, 6.43 spatial-locality slope, 6.46 matrix multiply, Ch. 9 figure 9.12 address translation. The catalog uses the figure URLs linked by the authors. |
| csapp3e-memory-text | [Pearson’s third-edition listing](https://www.pearson.com/en-us/subject-catalog/p/computer-systems-a-programmers-perspective/P200000003479/9780134123837): Ch. 6 The Memory Hierarchy. The listing is public, the licensed text is classified paid; no regional price or subscription availability claim. |
| csapp3e-cache-lab-a, csapp3e-cache-lab-b | [CS:APP 3e authors’ lab list](https://csapp.cs.cmu.edu/3e/labs.html), [official Cache Lab writeup](https://csapp.cs.cmu.edu/3e/cachelab.pdf): §4.2 (page 2) cache simulator; §4.3 (page 4) matrix transpose. No solutions included. |
| gnu-c-array-index | [GNU C Language Manual](https://www.gnu.org/software/c-intro-and-ref/manual/html_node/Pointers-and-Arrays.html), §14.11 Pointers and Arrays. |
| tf-image-classification-zh, tf-image-classification-en | [TensorFlow official Chinese](https://www.tensorflow.org/tutorials/images/classification?hl=zh-cn) and [English](https://www.tensorflow.org/tutorials/images/classification?hl=en) pages: dataset/validation split and overfitting. |
| tf-load-images-zh, tf-load-images-en | [TensorFlow official Chinese](https://www.tensorflow.org/tutorials/load_data/images?hl=zh-cn) and [English](https://www.tensorflow.org/tutorials/load_data/images?hl=en) pages: Keras loader and dataset creation. |
| tf-data-pipeline | [TensorFlow official tf.data guide](https://www.tensorflow.org/guide/data): dataset abstraction, element structure and input pipelines. |
| tf-overfit-zh | [TensorFlow official Chinese overfitting/underfitting page](https://www.tensorflow.org/tutorials/keras/overfit_and_underfit?hl=zh-cn): overfitting demonstration and mitigation. |
| python-list-zh, python-list-en | [Python official Chinese](https://docs.python.org/zh-cn/3/tutorial/datastructures.html#more-on-lists) and [English](https://docs.python.org/3/tutorial/datastructures.html#more-on-lists) tutorial: §5.1 Lists. |
| mdn-js-iterations-zh | [MDN JavaScript guide (Chinese)](https://developer.mozilla.org/zh-CN/docs/Web/JavaScript/Guide/Loops_and_iteration): loops and iteration. |

Difficulty and suggested prerequisite tags are bounded editorial labels, **not** a claim by the source provider or an inferred state of the learner. “Free” denotes publicly available reference metadata/material on the listed page; optional third-party notebook execution, hosting, compute, or enrollment is not priced by this catalog. Coverage is deliberately limited to these vetted subjects. Unsupported topics or combinations produce no recommendation, not a generic or model-fabricated link.

## Checkpoint tests

- Run the component verifier with python qa/e2_resource_match_unit.py: 10 synthetic, read-only unittest cases passed (exam/CSAPP and TensorFlow practice separation, purpose ranking, four filters, stable IDs, effective prerequisite readiness/unknown/gap, unrelated/candidate/hidden/conflicting records excluded, source metadata check).
- The matcher consumes only authorized target/goal titles, actual unmet criterion labels, and scoped effective formal prerequisite rows. The input scope and assessment truth must be determined by the domain service; the matcher is not a permission authority. It never reads raw notes, contacts sources, calls a model, marks learning complete or sets link check status/time.
- Real service/API and browser verification (including permission boundaries and link statuses/time) remains to the E2 integrated candidate; component test success is not an E2 acceptance result.

