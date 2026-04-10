# AIWeave

**GitHub-style workflow for AI-generated knowledge**

AIWeave is a collaborative research workspace where teams ingest source materials, query them with AI, and build structured documents through a review-and-merge workflow. It brings software engineering rigor to AI-assisted knowledge work: drafts are proposed, reviewed, approved, and merged into a shared main document—with full traceability to sources.

---

## Current Status

**This is an early-stage MVP.** The core platform is functional and tested, but features are still stabilizing.

### Currently Implemented

**Authentication & Users**
- Google and Microsoft SSO via Auth.js
- JWT-based backend authentication
- User identity management with multiple auth providers

**Project Management**
- Create projects with auto-generated main documents
- Project membership (owner/member roles)
- Member invitation and role management

**Source Document Pipeline**
- Upload PDF, Markdown, and Text files
- File storage with configurable storage root
- Document versioning (immutable versions)
- Ingestion pipeline: parse → chunk → embed → index
- Vector embeddings with pgvector
- Archive/unarchive sources

**AI Features**
- Configurable retrieval settings (top-k, score threshold)
- Query embedding and similarity search
- Ask AI with source citations
- Streaming and non-streaming responses

**Draft Workflow**
- Create drafts targeting specific document sections
- Private interaction threads per draft
- Citation linking to source chunks
- Review/approval workflow (approve/reject)
- Hash-based integrity checking

**Merge & Versioning**
- Append or replace merge modes
- Automatic version numbering
- Merge event tracking with citations
- Revision history per section
- Revert to previous versions

**Frontend UI**
- Sources management (upload, list, status tracking)
- Ask AI chat interface with citations
- Draft creation and editing
- Review interface
- Main document section browser with version history
- Diff viewing between versions

### Architecture Highlights

- Clean separation between backend API and frontend
- Immutable document versions
- Deterministic fake providers for testing (embedding, LLM)
- Full audit trail via merge events and review decisions

---

## Why This Exists

AI tools have become essential for research and analysis, but team workflows remain fragmented:

- **Insights stay trapped** in individual chat sessions
- **No structured review** for AI-generated content
- **Manual copy-paste** into documents loses context
- **Source attribution** is often missing or manual
- **Version control** for evolving knowledge is ad-hoc

AIWeave treats AI outputs as first-class artifacts that go through the same review processes as code: propose, discuss, refine, approve, merge.

---

## What Makes It Different

| Tool Type | Storage | Review | AI Integration | Source Tracking |
|-----------|---------|--------|----------------|-----------------|
| Notion/Google Docs | ✓ | Manual comments | Add-on | Manual |
| ChatGPT/Claude | Session only | None | Native | None |
| Simple RAG apps | ✓ | None | Basic | Limited |
| **AIWeave** | ✓ | PR-style workflow | Native + grounded | Automatic |

AIWeave is not a generic document editor or chat interface. It is purpose-built for **synthesizing AI-assisted research into reviewed, versioned knowledge** with full provenance.

---

## Core Features

### Document-Centered Workflow

Every project has a **Main Document** with 5 predefined sections:
- Overview
- Background
- Key Findings
- Ideas Discussion
- Conclusion

Changes flow through **Drafts** → **Review** → **Merge**, creating an auditable history.

### Grounded AI Q&A

Ask questions against your source library. Responses include:
- Generated answer
- Citations with excerpts
- Links to original sources
- Confidence scores

### Source Management

- Upload PDF, Markdown, TXT files
- Automatic parsing and chunking
- Vector indexing for retrieval
- Version tracking per document
- Archive/unarchive

### Review & Approval

- Submit drafts for review
- Approve or reject with comments
- Hash-based integrity verification
- Request re-review after changes

### Version History

- Every section tracks its versions
- Diff between any two versions
- Revert to historical versions
- Full audit trail of who changed what

---

## How It Works

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Sources   │────▶│  Ingestion   │────▶│   Index     │
│  (PDF/MD)   │     │Parse/Chunk/Embed    │  (pgvector) │
└─────────────┘     └──────────────┘     └─────────────┘
                                                │
                                                ▼
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│ Main Document│◀────│    Merge     │◀────│   Drafts    │
│  (5 sections)│     │  (append/replace)   │  (pending)  │
└─────────────┘     └──────────────┘     └──────┬──────┘
     ▲                                          │
     └──────────────────────────────────────────┘
                    Review & Approval
```

1. **Upload sources** to a project
2. **Ask AI** questions grounded in those sources
3. **Save insights** as drafts targeting specific sections
4. **Review** drafts with your team
5. **Merge** approved drafts into the main document
6. **Track history** and revert if needed

---

## Use Cases

**Research Teams**
- Build living literature reviews
- Track how conclusions evolve
- Maintain source attribution

**Consulting & Analysis**
- Collaborative report writing
- Client review workflows
- Version-controlled deliverables

**Product Teams**
- Competitive analysis documents
- User research synthesis
- Decision records with context

**Legal & Compliance**
- Document review workflows
- Audit trails for changes
- Source-cited analysis

---

## Tech Stack

**Backend**
- Python 3.11+
- FastAPI
- PostgreSQL 16 with pgvector
- SQLAlchemy 2.0
- Alembic migrations
- PyPDF2 for PDF parsing

**Frontend**
- Next.js 14
- React 18
- TypeScript
- Tailwind CSS
- Auth.js (NextAuth 5 beta)
- React Markdown

**Infrastructure**
- Docker Compose for PostgreSQL
- Local filesystem storage
- JWT-based auth between frontend/backend

---

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker (for PostgreSQL)

### Quick Start

```bash
# 1. Clone and enter directory
git clone <repository>
cd aiweave

# 2. Start PostgreSQL
docker-compose up -d

# 3. Set up environment
cp .env.example .env
# Edit .env with your Google/Microsoft OAuth credentials

# 4. Run database migrations
make db-migrate

# 5. Install and run backend
cd apps/api
pip install -e .
python -m uvicorn app.main:app --reload

# 6. Install and run frontend (in another terminal)
cd apps/web
npm install
npm run dev
```

Visit `http://localhost:3000` to access the application.

### Environment Variables

Required for OAuth (Google/Microsoft):
```
AUTH_GOOGLE_CLIENT_ID=
AUTH_GOOGLE_CLIENT_SECRET=
AUTH_MICROSOFT_CLIENT_ID=
AUTH_MICROSOFT_CLIENT_SECRET=
```

Internal (for development):
```
AUTH_TEST_MODE=true
INTERNAL_BACKEND_TOKEN_SECRET=<random-secret>
```

---

## Development

### Running Tests

```bash
# Backend tests
make api-test

# Frontend unit tests
make web-test

# E2E tests (requires running servers)
npx playwright test

# Linting and type checking
make lint
make typecheck
```

### Project Structure

```
aiweave/
├── apps/
│   ├── api/              # FastAPI backend
│   │   ├── app/
│   │   │   ├── api/v1/   # API endpoints
│   │   │   ├── models/   # SQLAlchemy models
│   │   │   ├── services/ # Business logic
│   │   │   └── schemas/  # Pydantic schemas
│   │   └── tests/
│   └── web/              # Next.js frontend
│       ├── app/          # Next.js app router
│       ├── components/   # React components
│       ├── hooks/        # Custom React hooks
│       └── tests/
├── docker-compose.yml    # PostgreSQL + pgvector
└── Makefile             # Common commands
```

---

## Roadmap

### Near Term (In Progress)
- [ ] Export to PDF/Markdown
- [ ] Bulk source upload
- [ ] Improved diff visualization
- [ ] Real-time collaboration indicators
- [ ] Internationalization (i18n) support - Korean, English

### Mid Term
- [ ] Real LLM provider integration (OpenAI, Anthropic)
- [ ] Real embedding providers
- [ ] Source document groups/collections
- [ ] @mention cross-references between documents
- [ ] Advanced search (semantic + keyword)

### Long Term
- [ ] Real-time collaborative editing
- [ ] Plugin system for custom parsers
- [ ] API for external integrations
- [ ] Mobile-responsive design improvements
- [ ] Self-hosted deployment guides

---

## Contributing

This project is in active development. Contributions are welcome but expect significant changes as the architecture stabilizes.

Areas where help is especially appreciated:
- Frontend UI/UX improvements
- Additional file format parsers
- Real LLM/embedding provider integrations
- Documentation and examples
- Bug reports and testing

Please open an issue before submitting significant changes.

---

## Vision

AIWeave aims to become the standard tool for teams doing AI-assisted research and knowledge synthesis. We believe that:

- **AI outputs should be reviewable** like code
- **Knowledge should be versioned** with full provenance
- **Sources should be traceable** without manual effort
- **Collaboration should be structured** around synthesis, not just storage

The goal is not to replace human judgment but to amplify it—giving teams the tools to build higher-quality shared understanding, faster.

---

## License

This project is licensed under the **Business Source License 1.1 (BSL 1.1)**.

### Summary

- **Source Available**: You can view, use, and modify the source code
- **Internal Use**: Free to use for internal company purposes
- **Non-Competing SaaS**: You may not offer AIWeave or substantially similar functionality as a commercial SaaS product
- **Future Open Source**: Automatically transitions to Apache 2.0 on April 10, 2030

### Full License Terms

See [LICENSE](./LICENSE) for the complete Business Source License terms, [LICENSE_APACHE](./LICENSE_APACHE) for the future Apache 2.0 license, and [README_LICENSE.md](./README_LICENSE.md) for detailed usage guidelines.

### TL;DR

✅ **You CAN**:
- Use AIWeave internally within your organization
- Modify and customize for your own use
- Self-host for your team
- Contribute to the project

❌ **You CANNOT** (without permission):
- Sell AIWeave as a SaaS product competing with the original
- Remove license notices or proprietary markings

---

## Acknowledgments

Built with:
- [FastAPI](https://fastapi.tiangolo.com/) - Modern web framework for Python
- [Next.js](https://nextjs.org/) - React framework for production
- [PostgreSQL](https://www.postgresql.org/) & [pgvector](https://github.com/pgvector/pgvector) - Database and vector search
- [Auth.js](https://authjs.dev/) - Authentication for the web
- [Tailwind CSS](https://tailwindcss.com/) - Utility-first CSS framework

---

## Support

- 📖 [Documentation](https://github.com/yourusername/aiweave/wiki) (coming soon)
- 🐛 [Issue Tracker](https://github.com/yourusername/aiweave/issues)
- 💬 [Discussions](https://github.com/yourusername/aiweave/discussions)

---

## Contributors

<a href="https://github.com/yourusername/aiweave/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=yourusername/aiweave" alt="Contributors" />
</a>

Made with ❤️ by the AIWeave team and contributors.
