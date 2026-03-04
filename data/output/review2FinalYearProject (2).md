# review2FinalYearProject (2)

## Madras Institute of Technology,

## Anna University, Chennai

### Department of Computer Technology

### CS 6811 – Project Work

### An Agentic System for Adaptive Dataset Generation and

### Fine-Tuning of Small Language Model for Edge AI

### Domain: Data Engineering, Edge AI

### Review 2

### Mentor: Dr. P. Jayashree

### (Professor and Head)

### Team 33

### Team Members:

### Lokesh D (2022503519)

### Sindhuja S (2022503029)

### Guru Aravindan V (2022503001)

### Date: Signature of the Mentor:

---

## 1. Introduction

### Edge AI is rapidly emerging as a critical computing paradigm due to its ability to deliver

### low-latency, privacy-preserving, and resource-efficient intelligence directly on end devices such

### as smartphones, Io T nodes, and embedded systems. Unlike cloud-based AI, Edge AI systems

### operate under severe constraints in memory, compute, and power, making Small Language

### Models (SLMs) the preferred choice for deployment.

### Although pretrained SLMs provide basic linguistic competence, their performance deteriorates

### when applied to domain-specific tasks such as intent classification, semantic parsing, and

### command understanding without task-specific fine-tuning. The principal bottleneck in fine-

### tuning SLMs is not the model architecture, but the availability of high-quality, task-aligned

### datasets.

### Manual dataset construction is time-consuming, expensive, and difficult to scale. Recent

### advancements in Generative AI have enabled synthetic dataset generation using large models;

### however, existing approaches are typically static, open-loop, and lack robust validation and

### adaptive refinement mechanisms. Current synthetic data generation methods rely on static

### prompts, fixed dataset sizes, and single-model validation strategies, which often result in noisy,

### ambiguous, or biased datasets.

### This project proposes an agentic framework that automatically converts user requirements

### into high-quality task-specific datasets using controlled multi-agent data generation, task-aware

### validation, and feedback-driven refinement, enabling efficient fine-tuning of SLMs for edge AI

### applications. The system is designed as a closed-loop, agent-driven framework that begins with

### requirement elicitation, employs multi-agent coordination for dataset generation, implements

### multi-layer validation mechanisms, and utilizes adaptive refinement based on downstream model

### performance to continuously improve dataset quality and model effectiveness.

## 2. Problem Statement

### Creating high-quality, task-specific datasets for fine-tuning Small Language Models (SLMs)

### remains a critical bottleneck in Edge AI systems. Existing synthetic data generation approaches

### suffer from the following fundamental limitations:

---

### 2.1. Static, Open-Loop Generation Without Adaptive Refinement

### Current synthetic data generation methods rely on static prompts and fixed dataset sizes in

### a one-shot generation paradigm. These approaches completely lack feedback-driven refine-

### ment mechanisms that leverage downstream model performance to iteratively improve dataset

### quality. The absence of closed-loop adaptation results in suboptimal datasets that cannot be

### systematically enhanced based on empirical evaluation.

### 2.2. Unreliable Single-Model Validation

### Validation of synthetic data predominantly depends on single-model judgments, which have

### been empirically demonstrated to exhibit high false-positive rates and unreliability—even when

### using frontier large language models. Smaller models fail entirely as validators. This single-

### point validation failure mode introduces significant label noise, ambiguity, and bias into the

### generated datasets, directly degrading SLM fine-tuning effectiveness.

### 2.3. Absence of Agentic Coordination for Training-Time Dataset Construction

### Existing multi-agent frameworks are exclusively focused on inference-time task execution and

### runtime resilience. The potential of coordinated multi-agent systems for systematic, controlled,

### and adaptive dataset generation during the training phase remains completely unexplored. No

### framework currently employs agent-based orchestration specifically optimized for constructing

### task-aligned datasets under edge AI constraints.

### 2.4. No Integrated Framework for Edge-Aware, Data-Efficient Dataset Engineering

### Current approaches are designed for large language models in cloud environments and do not

### address the unique constraints of edge deployment—limited memory, compute, and energy.

### Furthermore, existing methods, lacking data-efficient strategies that systematically emphasize

### relevance and task-alignment. There is no integrated solution that jointly addresses adaptive

### generation, robust validation, and feedback-driven refinement specifically optimized for small

### language models in resource-constrained edge environments.

### Therefore, there is a critical need for an adaptive, feedback-driven agentic framework that

### automatically constructs, validates, and refines task-specific datasets based on user-defined

### requirements ensuring data efficiency, validation reliability, and edge deployment suitability

### through closed-loop refinement.

---

## 3. Literature Survey


| S.No | Title of the Re- searchPaper | Journal Name andYear | ProposedWork | Limitations |
| --- | --- | --- | --- | --- |
| 1 | On the Effective- ness of LLM-as- a-Judge for Code Generation and Summarization | IEEE Transac- tions on Soft- ware Engineer- ing(2025) | Evaluates eight LLMs as automated judges for code generation and summarization, compar- ing their assessments with human evaluations tomeasurereliability. | Finds high false- positiveratesinfrontier models and poor per- formance in smaller models, exposing limitations of single- model validation and emphasizing the need for robust multi-layer evaluationstrategies. |
| 2 | Fine-Tuning LLMs for Anesthesiology via Compositional DataGeneration | IEEE Transac- tions on Emerg- ing Topics in Computational Intelligence (2025) | Proposes CDGen, a compositional syn- thetic data generation framework that expands limited anesthesiology records using a self- talk strategy to create high-quality Q&A pairs. The synthetic dataset is used to fine-tune LLMs, improving domain- specific medical QA performance. | Focused only on anesthesiology and dependent on large LLMs for data genera- tion. Lacksagent-based control, adaptive feed- back mechanisms, and optimization for small or edge-deployable models. |


---


| S.No | Title of the Re- searchPaper | Journal Name andYear | ProposedWork | Limitations |
| --- | --- | --- | --- | --- |
| 3 | Case Study: Fine- tuning Small Lan- guage Models for Accurate and Pri- vate CWE De- tection in Python Code | arXiv(2025) | Shows that a 350M- parameter SLM can be fine-tuned for CWE de- tection in Python us- ingsemi-supervisedsyn- thetic data generated by a large LLM and man- ually verified. Achieves strong accuracy with privacy-preserving on- premisedeployment. | Restricted to Python and a fixed CWE set. Requires significant manual dataset veri- fication and does not include agent-based or- chestration or adaptive feedbackrefinement. |
| 4 | Plug-in and Fine- tuning: Bridging the Gap between Small Language Models and Large LanguageModels | ACL(2025) | Proposes a plug-in fine- tuning framework where small language models (SLMs)selectivelylever- age the capabilities of large language models (LLMs) during training to enhance task perfor- mance, without depend- ingonLLMsatinference time. | The method still de- pendsonlargelanguage modelsduringthetrain- ing phase. It does not address automated dataset generation or adaptive data refine- ment, and its effective- nessinhighlyresource- constrained edge envi- ronments is not thor- oughlyevaluated. |


---


| S.No | Title of the Re- searchPaper | Journal Name andYear | ProposedWork | Limitations |
| --- | --- | --- | --- | --- |
| 5 | ResilioMate: A Resilient Multi- Agent Task Exe- cuting Framework for Enhancing Small Language Models | IEEE Access (2025) | Proposes a multi-agent framework to enhance SLM performance dur- ing task execution (in- ference). It uses spe- cialized agents (Assis- tant, Checker) and a dual-scale memory sys- tem (Short-term/Long- term)toreducecognitive loadandcorrecterrorsin real-time. | Focuses on inference- time resilience rather than training-time dataset construc- tion. The multi-agent coordination adds com- putational overhead during runtime, which may negate some la- tency benefits of using SLMsonedgedevices. |
| 6 | User-Driven Syn- theticDatasetGen- erationWithQuan- tifiableDifferential Privacy | IEEE Transac- tions on Artifi- cial Intelligence (2024) | Introduces a user- controlled synthetic data generation frame- work with measurable differential privacy guarantees, enabling customization of dataset properties while protect- ing sensitive informa- tion. | Primarily centered on privacy and user control, without agent- based orchestration, adaptive feedback loops, or downstream task-specific fine- tuning. Not evaluated for edge AI or model refinementscenarios. |


---


| S.No | Title of the Re- searchPaper | Journal Name andYear | ProposedWork | Limitations |
| --- | --- | --- | --- | --- |
| 7 | Knowledge Distil- lation and Dataset Distillation of Large Language Models: Emerging Trends, Chal- lenges, and Future Directions | Springer Artifi- cial Intelligence Review(2026) | Survey paper reviews recent advances in knowledge distillation and dataset distillation techniques for large language models. It analyzes methods for transferring knowledge from large models to smaller models and compressing datasets to improve efficiency, scal- ability, and deployment feasibility. | Thepaperisprimarilya surveyanddoesnotpro- pose a concrete imple- mentation framework. It focuses on model and dataset compres- sion rather than task- specific dataset gener- ation, validation, or agentic feedback mech- anisms for fine-tuning smalllanguagemodels. |
| 8 | Learning Eval- uation Models From Large Lan- guage Models for Sequence Generation | IEEE Transac- tions on Audio, SpeechandLan- guage Process- ing(2025) | The authors introduce a method for training eval- uation models using su- pervision signals from largelanguagemodelsto assess sequence genera- tionquality,reducingde- pendenceonhumaneval- uation. | The work focuses only on evaluation and does not address synthetic dataset generation or adaptive feedback loops. Integration with agentic workflows and edge AI constraints is notexplored. |


---


| S.No | Title of the Re- searchPaper | Journal Name andYear | ProposedWork | Limitations |
| --- | --- | --- | --- | --- |
| 9 | Data-Centric Fine- Tuning of Small Language Models for Automatic Ex- traction of Techni- calRequirements | IEEE Access (2025) | Introduces a data-centric fine-tuning method that uses a larger ”teacher” model (GPT-4-turbo) to systematically en- hance training data via prompt engineering. This enables SLMs to extract complex technical requirements in data-constrained, privacy-sensitive envi- ronments. | The approach relies on a static augmentation pipeline rather than a closed adaptive loop. It depends heavily on the quality of the teacher model’s prompts and mayintroducebiasfrom the teacher LLM if not carefully validated by experts. |
| 10 | Balancing Dif- ferential Privacy and Utility: A Relevance-Based Adaptive Pri- vate Fine-Tuning Framework for LanguageModels | IEEE Trans- actions on Information Forensics and Security(2025) | Presentsanadaptivefine- tuning framework that balances privacy and utility by selecting rele- vantdataforprivatefine- tuning of language mod- els. | While effective for privacy-aware fine- tuning, the framework does not address synthetic dataset generation, agentic dataset construction, or evaluation-driven refinement for small languagemodels. |
| 11 | EdgeAIGuard: Agentic LLMs for Minor Protection inDigitalSpaces | IEEE Internet of Things Journal (2025) | Presents an agentic LLM-based system deployed at the edge to protect minors by autonomously analyzing and moderating digital content under privacy andlatencyconstraints. | The framework focuses on inference-time decision-making and does not address training-time dataset generation, evaluation reliability, or feedback- driven refinement for modelfine-tuning. |


---


| S.No | Title of the Re- searchPaper | Journal Name andYear | ProposedWork | Limitations |
| --- | --- | --- | --- | --- |
| 12 | Matrix: Peer-to- Peer Multi-Agent Synthetic Data Generation for Large Language Models | arXiv(2025) | Proposes a matrix-based peer-to-peer multi-agent framework for synthetic data generation. Mul- tiple autonomous agents collaboratively generate, exchange, and validate synthetic data samples withoutcentralizedcoor- dination. The approach improves scalability, di- versity,androbustnessof datasets. | The framework is de- signed primarily for large language models and assumes high com- putational resources. It does not focus on task- specific dataset genera- tion, adaptive feedback- driven refinement, or fine-tuningofsmalllan- guage models. Edge AI constraints like limited memory, computation, and energy efficiency arenotaddressed. |


## 4. Research Gap Identified

### A systematic review of existing literature reveals the following critical research gaps:

### 1. Static and Non-Adaptive Dataset Generation

### Existing synthetic data generation approaches are predominantly static and open-loop, op-

### erating on fixed prompts and predetermined dataset sizes. These methods lack feedback-

### driven refinement mechanisms that leverage downstream model performance to iteratively

### improve dataset quality and task-alignment.

### 2. Inference-Centric Multi-Agent Frameworks

### Current multi-agent systems are exclusively designed for inference-time task execution and

### runtime error correction. Their application to training-time dataset construction, quality

### control, and adaptive generation for small language models remains entirely unexplored.

### 3. Absence of Robust Validation and Edge-Aware Data Efficiency

### Synthetic data validation predominantly relies on unreliable single-model judgments with

### high false-positive rates. Additionally, existing approaches prioritize dataset volume over

---

### quality, with no integrated framework that addresses multi-layer validation, data-efficient

### fine-tuning, and edge-specific resource constraints collectively.

## 5. Objectives

### The primary goal of this project is to design an agentic framework for adaptive dataset generation

### and fine-tuning of small language models that achieves cloud-comparable task performance

### entirely on-device, strictly balancing dataset quality with computational efficiency for edge AI

### deployment:

`•`

### Design an agentic framework for requirement-driven, closed-loop fine-tuning of small

### language models targeting edge AI applications, enabling automated dataset generation

### and model adaptation from high-level user specifications.

`•`

### Develop an adaptive multi-agent dataset generation approach that produces diverse, task-

### specific synthetic training data through coordinated agent collaboration, ensuring broad

### coverage of edge-relevant tasks and domain variations.

`•`

### Investigate multi-layer validation mechanisms to improve synthetic dataset quality by

### reducing ambiguity, hallucination, and label noise through robust verification strategies,

### incorporating both LLM-based and task-specific rule-based checks.

`•`

### Enable data-efficient fine-tuning of small language models for edge AI by prioritizing

### dataset quality, relevance, and task-alignment over raw dataset size, thereby reducing

### training time and computational requirements for resource-constrained deployment.

---

## 6. Architecture Diagram


**Figure 1: Proposed Agentic Framework Architecture**


The proposed architecture is an agentic, data-centric framework designed to improve small language

models through structured domain adaptation and task alignment. The system operates in three major

layers. First, the Domain Adaptation (Continued Pretraining – CPT) layer collects domain-specific

knowledge using a document parser, web research agent, and LLM-based expansion module, followed

by corpus cleaning to prepare high-quality training data. This data is used to perform continued

pretraining, enabling the base model to acquire domain knowledge. Second, the Task Alignment

(Supervised Fine-Tuning – SFT) layer employs multiple collaborative agents, including dataset discovery,

generation, critique, refinement, and validation modules, to automatically construct and filter high-

quality supervised datasets aligned with user requirements. Finally, the Model Training and Adaptive

Control layer performs Lo RA-based fine-tuning, quantization, evaluation, and iterative refinement based

on performance metrics. This layered and agent-driven design ensures scalable domain adaptation,

improved task alignment, and continuous model improvement through feedback-driven optimization.

## 7. Modules and Description

### The proposed agentic framework comprises five core modules that work in concert to enable

### adaptive dataset generation and efficient fine-tuning of Small Language Models for Edge AI

### deployment.

### 7.1. Requirement Understanding Module

### This module serves as the entry point of the system and interacts with the user to capture domain

### objectives, target tasks, dataset expectations, model constraints, hardware limitations, and de-

---

### ployment requirements. The extracted information is transformed into a structured requirement

### specification, which acts as a central control document guiding both the Domain Adaptation

### (CPT) and Task Alignment (SFT) stages. This ensures that all downstream processes remain

### aligned with user-defined goals and resource boundaries.

### Stage 1: Domain Adaptation (Continued Pretraining – CPT)

### 7.2. Domain Corpus Processing Module

### This module is responsible for acquiring and preparing domain-specific knowledge. It processes

### user-provided documents and gathers additional content from trusted external sources when

### necessary. The collected data undergoes systematic preprocessing, including text cleaning,

### abbreviation expansion, terminology normalization, frequency analysis, redundancy removal,

### and intelligent chunking. The objective is to construct a structured, high-quality domain corpus

### that is semantically coherent and optimized for continued pretraining.

### 7.3. CPT Training & Optimization Module

### This module performs continued pretraining of the selected Small Language Model (SLM) us-

### ing memory-efficient strategies such as QLo RA and parameter-efficient fine-tuning techniques.

### The goal is to enhance the model’s domain knowledge without significantly increasing compu-

### tational cost. Training configurations are dynamically adjusted based on resource constraints to

### ensure efficiency. The output of this stage is a domain-adapted intermediate model checkpoint

### that demonstrates improved contextual understanding within the target domain.

### Stage 2: Task Alignment (Supervised Fine-Tuning – SFT)

### 7.4. SFT Dataset Discovery & Generation Module

### This module identifies suitable public datasets when available and generates synthetic instruc-

### tion–response datasets aligned with the structured requirement specification. It ensures that

### the generated data reflects the defined task objectives, domain constraints, and expected out-

### put formats. The resulting dataset is standardized into instruction-based formats suitable for

### supervised fine-tuning.

---

### 7.5. Data Validation & Control Module

### To ensure dataset reliability, this module performs multi-layer validation processes. These

### include LLM-based semantic verification, schema compliance checks, label consistency valida-

### tion, redundancy detection, and noise filtering. This systematic validation reduces annotation

### errors, mitigates hallucinated samples, and enhances dataset quality before training.

### 7.6. SFT Training Module

### This module fine-tunes the domain-adapted SLM using supervised fine-tuning techniques opti-

### mized for computational efficiency. Parameter-efficient strategies are employed to reduce mem-

### ory consumption and training overhead. Additionally, quantization and compression methods

### are applied to prepare the final model for deployment in resource-constrained or edge environ-

### ments without significant performance degradation.

### 7.7. Adaptive Refinement Module

### Implements a feedback-driven closed loop that uses evaluation metrics to iteratively improve all

### upstream components. The Adaptive Refinement Agent analyzes model performance (ROUGE,

### BLEU, Perplexity) and triggers targeted refinements—augmenting domain corpus with under-

### represented terminology, adjusting generation prompts, tightening validation thresholds, or

### modifying training hyperparameters. This continuous improvement loop progressively en-

### hances dataset generation quality, validation strategies, and training parameters across refine-

### ment cycles, ensuring sustained model performance improvement.

## 8. Experimental Setup

### This experiment evaluates the proposed agentic CPT + SFT framework for building a domain-

### adapted Small Language Model (SLM) capable of converting unstructured customer complaints

### into structured JSON format for downstream processing at Sykes Ray Equities (I) Ltd (SREIL),

### a broking company.

---


**Table 2: Experimental Setup Configuration**



| Component | Details |
| --- | --- |
| OperatingSystem | Windows11 |
| ProgrammingLanguage | Python3.10 |
| Libraries/Frameworks | HuggingFaceTransformers,PEFT,TRL,Datasets,PyTorch 2.0,Sentence-Transformers |
| TrainingPlatform | GoogleColab |
| GPU | NVIDIATeslaT4(16GBVRAM) |
| SystemRAM | 12.7GB |
| DiskSpace | 78.2GB |


### 8.1. Base Model Configuration

`•`

### Model :Qwen 2.5–0.5 B

`•`

### Selection Rationale : The model was selected due to its lightweight architecture, com-

### putational efficiency, and suitability for edge deployment. Its compact size makes it ideal

### for experimentation under constrained hardware conditions while maintaining strong

### language understanding capabilities.

### 8.2. Domain Adaptation (CPT) Setup

### To improve domain knowledge specific to financial brokerage complaint handling, the model was

### subjected to Continued Pretraining (CPT) using a corpus generated by the proposed multi-agent

### system.

`•`

### Corpus Size : 94,037 characters

`•`

### Source : Agent-generated domain knowledge corpus for SREIL complaint processing

`•`

### Training Strategy : QLo RA-based parameter-efficient adaptation

---

#### 8.2.1. Perplexity Evaluation (Domain-Level)

### Metric Base Model CPT Model

### Average Perplexity 227.91 68.70

### Improvement 69.9% reduction


**Table 3: Domain-Level Perplexity Comparison**


### This significant reduction in perplexity demonstrates effective domain adaptation and improved

### contextual understanding within the brokerage complaint domain.

#### 8.2.2. General Knowledge Stability Test (Wiki Text-2)

### To ensure that domain adaptation did not degrade general language capability, evaluation was

### performed on the Wiki Text-2 dataset.

### Metric Base Model CPT Model

### General PPL 28.13 32.59

### Change -15.8%


**Table 4: General Knowledge Stability Evaluation**


### The slight increase in perplexity indicates minimal degradation in general language understand-

### ing, confirming that domain adaptation did not cause catastrophic forgetting.

### 8.3. Supervised Fine-Tuning (SFT) Setup

### Following CPT, the domain-adapted intermediate model was fine-tuned for structured complaint

### parsing.

`•`

### Dataset Size:

### 50 structured JSON samples

`•`

### Source: Generated using the proposed multi-agent system

`•`

### Task: Convert unstructured complaint text into structured JSON format

---

`•`

### Training Method: QLo RA-based Supervised Fine-Tuning

### Each training sample consists of:

`•`

### Instruction: Parse customer complaint

`•`

### Input: Raw complaint text

`•`

### Output: Structured JSON schema

### The SFT stage aligns the domain-adapted model with the specific downstream automation

### requirement of SREIL.

### 8.4. SFT Evaluation Results

#### Per-Class Accuracy

### Class Correct/Total Accuracy

### complaint 15/20 75.0%

### query 12/12 100.0%

### request 6/8 75.0%


**Table 5: Per-Class Accuracy for SFT Model**


### 8.5. Fine-Tuning Configuration

### The model was fine-tuned using QLo RA (Quantized Low-Rank Adaptation), enabling efficient

### adaptation on limited GPU memory.

### Configuration Parameters:

`•`

### Quantization: 4-bit Normal Float (NF 4)

`•`

### Lo RA Rank: 8

`•`

### Target Modules: q proj , v proj

### This configuration ensures memory efficiency while maintaining task-specific performance.

---

## 9. Implementation

### 9.1. Dataset Discovery & Generation Module

### The Dataset Discovery & Generation Module operates in two sequential stages: (1) Domain

### Adaptation through Continued Pretraining (CPT) and (2) Task Alignment through Supervised

### Fine-Tuning (SFT). Each stage employs specialized multi-agent systems for data collection,

### generation, and quality control.

#### 9.1.1. CPT Data Collector System

### Overview: The CPT Data Collector System is implemented as a multi-agent pipeline orches-

### trated using Lang Graph, where each agent performs a specialized task in transforming raw

### documents into a high-quality domain corpus for continued pretraining (CPT).

### The architecture ensures modularity, traceability, and iterative refinement, enabling scalable

### domain adaptation for Small Language Models (SLMs).

### 1. Document Parser Agent The Document Parser Agent is responsible for multi-format

### document ingestion and structured text extraction. It supports PDF, DOCX, TXT, Markdown

### (MD), and HTML formats using dedicated parsing libraries.

### The agent automatically detects file types, extracts clean text while preserving structural infor-

### mation, identifies embedded URLs for further processing, and generates metadata such as word

### count, page count, and format type.

---


**Figure 2: Document Parser Agent Output: Structured document objects containing cleaned**


### text, metadata, extracted URLs, and raw content

### Output: Structured document objects containing cleaned text, metadata, extracted URLs, and

### raw content.

### 2. Knowledge Extractor Agent The Knowledge Extractor Agent performs domain knowl-

### edge mining from parsed documents. It detects abbreviations using regex patterns, extracts

### technical terms through frequency-based NLP analysis, identifies noun phrases representing

### domain concepts, and captures contextual snippets around key terms.

### Extracted knowledge elements are categorized into:

`•`

### Abbreviations

`•`

### Technical terms

`•`

### Domain entities

`•`

### Processes

`•`

### Standards

### This structured knowledge base enables targeted expansion and grounding during subsequent

### stages.

---


**Figure 3: Knowledge Extractor Agent Output: Domain knowledge repository with ranked terms**


### and contextual information

### Output: Domain knowledge repository with ranked terms and contextual information.

### 3. LLM Expansion Agent The LLM Expansion Agent uses Google Gemini 1.5 Flash to

### expand extracted abbreviations and technical terms into detailed definitions and structured

### explanations.

### For each term, the agent generates:

`•`

### Full form (for abbreviations)

`•`

### Domain-specific definition

`•`

### Practical usage examples

`•`

### Related terms and contextual relationships

### Prompt templates ensure explanations remain domain-grounded and educationally structured

### for SLM training. Rate limiting and error handling are implemented for stable API interaction.

---


**Figure 4: LLM Expansion Agent Output: Knowledge-enriched corpus segments with structured**


### definitions and examples

### Output: Knowledge-enriched corpus segments with structured definitions and examples.

### 4. Web Research Agent The Web Research Agent enhances corpus diversity by retrieving

### authoritative web content. It uses Tavily for domain-aware search and Trafilatura for clean text

### extraction from web pages.

### The agent:

`•`

### Searches relevant financial-domain queries

`•`

### Extracts structured content

`•`

### Filters boilerplate, ads, and navigation text

`•`

### Validates domain relevance

### This step improves corpus coverage and ensures exposure to updated external knowledge.

---


**Figure 5: Web Research Agent Output: Curated web-derived articles with metadata and cleaned**


### text

### Output: Curated web-derived articles with metadata and cleaned text.

### 5. Data Quality Agent The Data Quality Agent ensures that the final corpus meets high-

### quality training standards. It performs:

`•`

### Exact deduplication using SHA-256 hashing

`•`

### Near-duplicate detection using Jaccard similarity (¿85% threshold)

`•`

### Length filtering

`•`

### Multi-dimensional quality scoring (structure, vocabulary diversity, coherence)

`•`

### Noise removal (boilerplate, disclaimers, navigation artifacts)

### Each document receives a quality score, and only documents exceeding the threshold are

### retained.

### Algorithm (Quality Control - CPT):

1. If input corpus is empty, return empty corpus.

2. Length Filtering : Filter documents based on token length:

`𝑇 𝑡 𝑇 𝑡`

← { ∈ : min len ≤ | | ≤ max len }

---

3. Exact Deduplication : Remove identical documents using SHA-256 hashing.

`𝑇`

3.1 Initialize empty hash set SEEN and filtered set

`𝑡 𝑇`

3.2 For each document ∈ :

`ℎ 𝑡`

← SHA 256 ( )

`ℎ ℎ 𝑡 𝑇`

3.3 If ∉ SEEN, add to SEEN and to

#### Near-duplicate Detection

4. : Remove semantically similar documents using Jaccard similarity.

`𝑇`

4.1 Initialize empty set

`𝑡 𝑇`

`∈`

4.2 For each document :

duplicate ← FALSE

`𝑢 𝑇`

4.3 For each document ∈ :

𝑡, 𝑢 > .

if Jaccard Similarity ( ) 0 85 then set duplicate ← TRUE

`𝑡 𝑇`

4.4 If not duplicate, add to

5. Quality Scoring : Compute multi-dimensional quality score for each document.

`𝑡 𝑇 𝑡`

6. For each document ∈ , compute score ← Calculate Quality Score ( ) :

6.1 Tokenize document into words and sentences

`𝑞`

6.2 Initialize ← 0

6.3 Length Score (0.3) :

𝑞 . ,

 + 0 3 min ≤ | words | ≤ max

``

``

``

``

``

`𝑞 ← 𝑞 . , >`

+ 0 2 | words | threshold

``

``

``

` 𝑞,`

otherwise

``

``

6.4 Sentence Structure Score (0.2) :

`𝑞 𝑞 .`

if | sentences | ≥ 3 then ← + 0 2

6.5 Capitalization Score (0.2) :

`←`

capitalized count of sentences with initial capital

capitalized

> . 𝑞 𝑞 .

if 0 7 then ← + 0 2

| |

sentences

---

6.6 Alphanumeric Ratio Score (0.1) :

alnum ← count of alphanumeric characters

alnum

> . 𝑞 𝑞 .

if 0 7 then ← + 0 1

`𝑡`

| |

#### Vocabulary Diversity Score (0.2)

6.7 :

`𝑤 𝑤`

`← |{ ∈ }|`

unique words : words

unique words

`> . 𝑞 ← 𝑞 + .`

if 0 5 then 0 2

| |

words

𝑞, .

6.8 Return min ( 1 0 )

7. Apply quality threshold filtering:

`𝜃 𝑡 𝑇 ′`

`≥`

if score then add to

`𝑇 ′`

8. Return cleaned, deduplicated, and quality-filtered corpus


**Figure 6: Cleaned Corpus Output**


`𝑇 𝜃`

### Input: Raw text corpus , quality threshold (default: 0.7)

---

`𝑇`

`′`

### Output: Cleaned domain corpus with quality scores

### 6. Continued Pretraining (CPT) Objective: To adapt the base Small Language Model

### (Qwen 2.5–0.5 B) to the financial complaint domain before task-specific fine-tuning.

### The cleaned domain corpus is used for unsupervised continued pretraining. This stage improves

### the model’s internal representation of domain-specific terminology, processes, and contextual

### patterns.

### Training Procedure:

### 1. Model Initialization: Load Qwen 2.5–0.5 B in 4-bit NF 4 quantized mode.

### 2. QLo RA Injection: Attach low-rank adapters (rank=8, alpha=16, dropout=0.05) to at-

### tention layers (q proj, v proj).

### 3. Training Objective: Standard causal language modeling loss (next-token prediction).

### 4. Data Input: Cleaned domain corpus generated by the CPT Data Collector System.

### The output of this stage is a domain-adapted intermediate checkpoint .

### Effectiveness: Perplexity evaluation showed a reduction from 227.91 (base) to 68.70 after CPT,

### representing a 69.9% improvement, confirming enhanced domain understanding.


**Figure 7: CPT Training Curve: Perplexity reduction from 227.91 to 68.70 over 3 epochs**


#### 9.1.2. SFT Multi-Agent Generation System

### Overview The SFT pipeline is implemented as a collaborative multi-agent synthetic data

### generation framework , ensuring high-quality complaint-to-JSON training samples through

### structured validation and iterative refinement.

---

### 1. Generator Agent The Generator Agent creates synthetic training examples using domain

### corpus grounding and predefined JSON schema templates.

### It constructs prompt instructions that ensure:

`•`

### Compliance with required output schema

`•`

### Domain alignment

`•`

### Variation across examples

### If feedback is received, the generator revises outputs accordingly.


**Figure 8: Generator Agent Output: Synthetic complaint-to-JSON training examples with**


### schema compliance

### 2. Critic Agent The Critic Agent evaluates generated examples across four dimensions:

`•`

### Schema compliance

`•`

### Factual grounding against corpus

`•`

### Diversity relative to existing samples

`•`

### Overall clarity and usefulness

### It produces structured feedback reports containing scores and improvement suggestions.

---


**Figure 9: Critic Agent Output: Structured feedback report with evaluation scores and improve-**


### ment suggestions

### 3. Judge Agent The Judge Agent applies rule-based threshold logic to determine whether an

### example is:

`•`

### ACCEPTED

`•`

### REJECTED

`•`

### SENT FOR REVISION

### Hard constraints (schema validity, hallucination limits) and soft thresholds (quality scores)

### guide decisions.

### 4. Orchestrator Agent The Orchestrator coordinates the entire generation workflow. It:

`•`

### Retrieves relevant corpus context

`• → →`

### Invokes Generator Critic Judge

`•`

### Manages revision loops (max 2 retries)

`•`

### Handles duplicate detection

`•`

### Maintains generation state

### This ensures consistency, quality control, and controlled dataset growth.

---


**Figure 10: Orchestrator Agent Workflow: End-to-end coordination of multi-agent SFT genera-**


### tion

### 5. Supervised Fine-Tuning (SFT) Objective: To align the domain-adapted model to the

### specific downstream task of converting unstructured customer complaints into structured JSON

### format.

### After CPT, the intermediate model undergoes supervised fine-tuning using the validated syn-

### thetic dataset generated by the multi-agent SFT pipeline.

### Training Procedure:

### 1. Model Loading: Load CPT-adapted checkpoint with QLo RA adapters.

### 2. Dataset Format: Instruction–response pairs where:

`•`

### Input: Raw customer complaint text

`•`

### Output: Structured JSON representation

### 3. Loss Function: Supervised cross-entropy loss on target JSON tokens.

### 4. Quantization: Maintain 4-bit NF 4 quantization for efficient training.

### 5. Checkpoint Saving: Export final task-aligned model.

### This stage enables the model to learn structured output generation while leveraging the enhanced

### domain knowledge acquired during CPT.

---


**Figure 11: SFT Training Curve: Loss reduction and accuracy improvement over 5 epochs**


#### 9.1.3. Supporting Tools

### Corpus Retriever Uses sentence-transformer embeddings and FAISS indexing to retrieve

### top-k relevant corpus chunks for grounding generation, reducing hallucination.

### Deduplication System Uses hash-based exact matching and embedding-based semantic sim-

### ilarity (cosine threshold 0.85) to prevent dataset redundancy.

### Structure Validator Automatically infers JSON schema and validates generated samples for

### required fields, correct data types, and structural integrity.

---

## 10. Results and Analysis

### 10.1. Module-wise Output and Inference


**Table 6: Module-wise Output Analysis**



| Module | Output | Inference |
| --- | --- | --- |
| CPTDataCollec- torSystem | Cleaned domain corpus (94,037characters) | Multi-agent pipeline enriched fi- nancialterminologyandbrokerage- specific knowledge. Deduplication and quality filtering ensured high signal-to-noiseratioforCPT. |
| CPTTraining | Domain-adapted inter- mediatemodel | Average perplexity reduced from 227.91 to 68.70 (69.9% improve- ment), confirming strong domain adaptation. |
| SFT Multi-Agent Generation | 50 validated complaint- to-JSONsamples | Multi-agent validation ensured schema compliance and minimized hallucinatedstructuredfields. |
| SFTTraining | Task-aligned structured parsingmodel | Model successfully learned struc- tured JSON generation from raw complaints. |
| Deployment Op- timization | 4-bitQLoRAoptimized model | Efficient inference under con- strainedhardware |


### 10.2. 10.2 Domain Adaptation Impact (CPT Analysis)


**Table 7: Performance Comparison: Base Model vs Fine-Tuned Model**



| Metric | BaseModel | Fine-TunedModel | Improvement |
| --- | --- | --- | --- |
| PerplexityComparison(DomainEvaluation) GeneralKnowledgeStability(WikiText-2) | 227.91 28.13 | 68.70 32.59 | -69.9% +15.8% |


---


**Figure 12: Specialization vs. Stability**


### Inference

### The 69.9% reduction in domain perplexity demonstrates that the agent-generated corpus sig-

### nificantly improved the model’s financial-domain understanding. Although general-domain

### perplexity increased slightly (+15.8%), the change remains within an acceptable range, indi-

### cating stable knowledge retention without catastrophic forgetting. Overall, CPT effectively

### enhanced domain specialization while preserving general language capability.

### 10.3. 10.3 Task Alignment Impact (SFT Analysis)


**Table 9: Performance Evaluation of SFT Model**


### Metric Value

### Total Evaluation Samples 40

### Overall Accuracy 82.50%

### Complaint Class Accuracy 75.0%

### Query Class Accuracy 100.0%

### Request Class Accuracy 75.0%


**Table 8: SFT Model Classification Performance**


---

#### Confusion Matrix

### complaint query request

### complaint 15 3 2

### query 0 12 0

### request 2 0 6


**Table 9: Confusion Matrix for SFT Classification**


### Inference

### The Supervised Fine-Tuning (SFT) stage achieved an overall classification accuracy of 82.50%,

### demonstrating effective alignment of the domain-adapted model with the structured complaint

### parsing task.

## 11. References

[1] L. M¨ uller, N. Schwarz, L. B¨ ocking, and A. Bereczuk, ”Data-Centric Fine-Tuning of Small

IEEE Access

Language Models for Automatic Extraction of Technical Requirements,” , vol. 13,

pp. 135301–135315, 2025, doi: 10.1109/ACCESS.2025.3591739.

[2] Y. Li et al., ”Fine-Tuning LLMs for Anesthesiology via Compositional Data Generation,” IEEE

Transactions on Emerging Topics in Computational Intelligence , vol. 9, no. 6, pp. 4051-4065,

Dec. 2025, doi: 10.1109/TETCI.2025.3567602.

[3] G. Crupi, R. Tufano, A. Velasco, A. Mastropaolo, D. Poshyvanyk and G. Bavota, ”On the Effective-

ness of LLM-as-a-Judge for Code Generation and Summarization,” IEEE Transactions on Soft-

ware Engineering , vol. 51, no. 8, pp. 2329-2345, Aug. 2025, doi: 10.1109/TSE.2025.3586082.

[4] B. -C. Tai, Y. -T. Tsou, S. -C. Li, Y. Huang, P. -Y. Tsai and Y. -C. Tsai, ”User-Driven Syn-

thetic Dataset Generation With Quantifiable Differential Privacy,” IEEE Transactions on Services

Computing , vol. 16, no. 5, pp. 3812-3826, Sept.-Oct. 2023, doi: 10.1109/TSC.2023.3287239.

[5] Y. Xiong, M. Huang, X. Liang, and M. Tao, ”Resilio Mate: A Resilient Multi-Agent Task

Executing Framework for Enhancing Small Language Models,” IEEE Access , vol. 13, pp. 1–1,

2025, doi: 10.1109/ACCESS.2025.3529884.

[6] K. Kim, J. Jang, J. Choi, Y. Lee, K. Jin, and Y. Kim, ”Plug-in and Fine-tuning: Bridging the

Gap between Small Language Models and Large Language Models,” Proceedings of the 63 rd

---

Annual Meeting of the Association for Computational Linguistics (ACL 2025) , Vienna, Austria,

pp. 5434–5452, July 2025, doi: 10.18653/v 1/2025.acl-long.271.

[7] Md. A. Bappy, H. Mustafa, P. Saha, and R. Salehat, ”Case Study: Fine-tuning Small Lan-

guage Models for Accurate and Private CWE Detection in Python Code,” ar Xiv preprint ,

ar Xiv:2504.16584, 2025, doi: 10.48550/ar Xiv.2504.16584.

[8] L. Fang et al., ”Knowledge distillation and dataset distillation of large language models: emerging

trends, challenges, and future directions,” Artificial Intelligence Review , vol. 59, no. 1, p. 17,

2026, doi: 10.1007/s 10462-025-11423-3.

[9] C. Wang et al., ”Learning Evaluation Models From Large Language Models for Sequence Gener-

ation,” IEEE Transactions on Audio, Speech and Language Processing , vol. 33, pp. 2902-2917,

2025, doi: 10.1109/TASLPRO.2025.3587460.

[10] N. Wang et al., ”Balancing Differential Privacy and Utility: A Relevance-Based Adaptive Private

Fine-Tuning Framework for Language Models,” IEEE Transactions on Information Forensics and

Security , vol. 20, pp. 207-220, 2025, doi: 10.1109/TIFS.2024.3516579.

[11] G. Mujtaba, S. Ali Khowaja and K. Dev, ”Edge AIGuard: Agentic LLMs for Minor Protection

in Digital Spaces,” IEEE Internet of Things Journal , vol. 12, no. 17, pp. 34992-35000, 1 Sept.

2025, doi: 10.1109/JIOT.2025.3574961.

[12] D. Wang et al., ”Matrix: Peer-to-Peer Multi-Agent Synthetic Data Generation Framework,” ar Xiv

preprint , ar Xiv:2511.21686, 2025.

[13] P. A. Osorio-Marulanda, G. Epelde, M. Hernandez, I. Isasa, N. M. Reyes, and A. B. Iraola,

”Privacy Mechanisms and Evaluation Metrics for Synthetic Data Generation: A Systematic

Review,” IEEE Access , vol. 12, pp. 88048–88074, 2024, doi: 10.1109/ACCESS.2024.3417608.