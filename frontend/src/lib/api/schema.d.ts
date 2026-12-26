export interface paths {
    "/api/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Health
         * @description Liveness plus a real database round-trip.
         */
        get: operations["health_api_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/config": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Config
         * @description Enum vocabularies and limits, so a client never hard-codes them.
         */
        get: operations["config_api_config_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/counts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Counts
         * @description One count per section, every one of them the course's own (ADR-060).
         *
         *     Learned instructions are the professor's (ADR-059), and a student counts once they have
         *     run a session in the course.
         */
        get: operations["counts_api_counts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Auth:Cookie.Login */
        post: operations["auth_cookie_login_api_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Auth:Cookie.Logout */
        post: operations["auth_cookie_logout_api_auth_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/register": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Register:Register */
        post: operations["register_register_api_auth_register_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/request-verify-token": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Verify:Request-Token */
        post: operations["verify_request_token_api_auth_request_verify_token_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/verify": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Verify:Verify */
        post: operations["verify_verify_api_auth_verify_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/forgot-password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reset:Forgot Password */
        post: operations["reset_forgot_password_api_auth_forgot_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/reset-password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Reset:Reset Password */
        post: operations["reset_reset_password_api_auth_reset_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/mode": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Auth Mode
         * @description Public, both modes: how the frontend should authenticate.
         */
        get: operations["read_auth_mode_api_auth_mode_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/whoami": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Whoami
         * @description Header mode: who the gateway headers name, and whether that is a granted professor.
         *
         *     401 without valid headers. Never creates or promotes an account.
         */
        get: operations["whoami_api_auth_whoami_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Read Current User
         * @description The frontend's session check: 401 with no cookie, the professor's account otherwise.
         *
         *     In header mode: 401 without gateway headers, 403 ``not_professor`` for a student.
         *
         *     ``is_verified`` drives the Studio's "verify your email" banner.
         */
        get: operations["read_current_user_api_auth_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Courses
         * @description The professor's own courses, newest first, with what has been built in each.
         */
        get: operations["list_courses_api_courses_get"];
        put?: never;
        /**
         * Create Course
         * @description Create an empty course owned by the professor creating it.
         *
         *     The professor picks a subject and question types; the capabilities are worked out from the
         *     types and stored with them (ADR-054). A new course enables every question blueprint this
         *     install can offer (ADR-086), or the ``allowed_blueprints`` named; its styles are designed
         *     on those.
         */
        post: operations["create_course_api_courses_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/overview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Courses Overview
         * @description The course list's dashboard: each of the professor's courses, and recent activity.
         */
        get: operations["courses_overview_api_courses_overview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/catalog": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Assessment Catalog
         * @description Subjects, question types and capabilities, for choosing what a new course assesses.
         */
        get: operations["assessment_catalog_api_courses_catalog_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/{course_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Course */
        get: operations["get_course_api_courses__course_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Course
         * @description Rename a course, change its description, its subject, the question types it allows, or
         *     whether its new questions may carry figures.
         */
        patch: operations["update_course_api_courses__course_id__patch"];
        trace?: never;
    };
    "/api/books": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Books
         * @description Every imported book in the course, newest first.
         *
         *     ``usable_only`` restricts the list to books that have sections to generate
         *     from, which is what a generation form needs.
         */
        get: operations["list_books_api_books_get"];
        put?: never;
        /**
         * Import Book
         * @description Check an uploaded book document, store it, and import it as a background job.
         *
         *     The type, the size, a JSON document's structure and whether a PDF opens are
         *     checked here, so the professor still sees those refusals in the import dialog.
         *     Extracting a PDF's text is :func:`run_book_import`'s, after the ``202``.
         *
         *     Reading the spooled file synchronously is safe here: the route runs in a
         *     worker thread, so it does not block the event loop.
         */
        post: operations["import_book_api_books_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/books/youtube": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Import Youtube
         * @description Import a YouTube video's transcript as timestamped chunks; the video is never downloaded.
         *
         *     A ``422`` with code ``transcript_unavailable`` means the fetch failed and nothing was
         *     stored: send the same request again with ``transcript`` pasted. The same video again
         *     returns the source already imported; a different pasted transcript becomes its next version.
         */
        post: operations["import_youtube_api_books_youtube_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/books/{book_id}/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Import Book Version
         * @description Re-import a book's file as its next chunk version, as a background job.
         *
         *     The same file again changes nothing. A changed one adds a version and makes it
         *     current; the earlier version's chunks stay, so questions citing them still resolve.
         */
        post: operations["import_book_version_api_books__book_id__versions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/books/{book_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Book
         * @description One book: import status, warnings, and how many chunks its current version has.
         */
        get: operations["get_book_api_books__book_id__get"];
        put?: never;
        post?: never;
        /**
         * Delete Book
         * @description Delete a book, its chunks and its retained document.
         *
         *     Refuses with 409 while questions cite the book, naming how many. ``force``
         *     proceeds anyway; the questions are kept and their citations are stranded.
         */
        delete: operations["delete_book_api_books__book_id__delete"];
        options?: never;
        head?: never;
        /**
         * Update Book
         * @description Edit a book's labels. Omitted fields are left as they are.
         */
        patch: operations["update_book_api_books__book_id__patch"];
        trace?: never;
    };
    "/api/books/{book_id}/source": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Book Source
         * @description The original PDF as uploaded, for in-browser rendering.
         *
         *     Only a book imported from a PDF (``SourceFormat.BOOK_PDF``) has a source
         *     file worth serving back -- a DOCX or PPTX (or an old JSON book) has no PDF
         *     to render, even though it also retains its uploaded file.
         *
         *     Not a download: no ``filename`` is passed to ``FileResponse``, so no
         *     ``Content-Disposition: attachment`` header is sent, and a PDF-rendering
         *     client can fetch it inline.
         */
        get: operations["get_book_source_api_books__book_id__source_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/curriculum/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Versions
         * @description Every curriculum version in the course, newest first, plus which one is approved.
         */
        get: operations["list_versions_api_curriculum_versions_get"];
        put?: never;
        /**
         * Import Taxonomy
         * @description Validate and import a fixed Topic -> Subtopic taxonomy document.
         */
        post: operations["import_taxonomy_api_curriculum_versions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/curriculum/drafts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Draft With Ai
         * @description Ask the LLM to propose a taxonomy from what the professor wrote. Nothing is saved.
         *
         *     The draft opens in the builder; it becomes a curriculum version only when the
         *     professor saves it there (ADR-052).
         */
        post: operations["draft_with_ai_api_curriculum_drafts_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/curriculum/document-guide": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Document Guide
         * @description What a valid taxonomy document is, and the prompt that produces one.
         *
         *     Rendered from the taxonomy contract rather than written out here, so a client
         *     cannot describe a document this application would refuse. The prompt is
         *     advisory: it grants nothing, and every upload is still validated in full.
         */
        get: operations["document_guide_api_curriculum_document_guide_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/curriculum/approved": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Approved
         * @description The curriculum version question generation is allowed to use, in this course.
         */
        get: operations["get_approved_api_curriculum_approved_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/curriculum/versions/{version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Version
         * @description One curriculum version with its full Topic -> Subtopic hierarchy.
         */
        get: operations["get_version_api_curriculum_versions__version_id__get"];
        put?: never;
        post?: never;
        /**
         * Delete Version
         * @description Delete a curriculum version, its topics and its subtopics.
         *
         *     Refuses with 409 while questions or students still name it, reporting every
         *     count. ``force`` proceeds anyway and the references are stranded. Two cases
         *     have no ``force`` path -- a frozen question set names the version, or it is
         *     the approved one -- because neither leaves a professor anything to decide.
         */
        delete: operations["delete_version_api_curriculum_versions__version_id__delete"];
        options?: never;
        head?: never;
        /**
         * Update Version
         * @description Rename a curriculum version. Its status and its tree are unchanged.
         */
        patch: operations["update_version_api_curriculum_versions__version_id__patch"];
        trace?: never;
    };
    "/api/curriculum/versions/{version_id}/tree": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Update Tree
         * @description Edit a version's tree in place: rename, add, reorder and soft-delete (ADR-050).
         *
         *     The body is the whole tree as it should now be. A row that is no longer listed is hidden, not
         *     removed, so anything that points at it still resolves. The version's status is unchanged, so
         *     editing the active taxonomy changes what the product uses immediately.
         */
        put: operations["update_tree_api_curriculum_versions__version_id__tree_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/curriculum/versions/{version_id}/activate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Activate Version
         * @description Make an already-approved curriculum version the live one in its course again.
         */
        post: operations["activate_version_api_curriculum_versions__version_id__activate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/curriculum/topics/{topic_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Topic
         * @description Edit a topic's display name. Its stable id is untouched (ADR-021).
         */
        patch: operations["update_topic_api_curriculum_topics__topic_id__patch"];
        trace?: never;
    };
    "/api/curriculum/subtopics/{subtopic_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Subtopic
         * @description One subtopic: its approved definition and any legacy textbook evidence.
         */
        get: operations["get_subtopic_api_curriculum_subtopics__subtopic_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Subtopic
         * @description Edit a subtopic's display name.
         *
         *     The stable id is not recomputed, so any weakness a student has been measured
         *     for on this skill stays attached to it (ADR-021).
         */
        patch: operations["update_subtopic_api_curriculum_subtopics__subtopic_id__patch"];
        trace?: never;
    };
    "/api/questions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Questions
         * @description The question bank, newest first, with counts by lifecycle status.
         *
         *     ``blueprint_id`` (repeatable) keeps questions of those blueprints (ADR-086).
         *     ``status`` and ``topic_id`` (each repeatable: ``?status=a&status=b`` keeps
         *     either), ``curriculum_version_id``, ``chunk_id`` and ``run_id`` narrow the
         *     listing; without them nothing is hidden. The API does not filter by
         *     default even though the page does, because a caller reading the bank over
         *     JSON has no way to discover rows an unrequested default removed.
         *     ``status_counts``, ``curriculum_version_counts`` and ``total`` always
         *     describe the whole bank, so a filtered listing still says how much it is
         *     showing of what.
         */
        get: operations["list_questions_api_questions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/questions/review-queue": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Review Queue
         * @description The next question awaiting a professor verdict, plus progress counts.
         *
         *     The queue holds no state. ``after`` is a plain cursor over question ids,
         *     which is what lets a professor skip a question -- and lets a submitted
         *     review advance to the next one -- without a stored position per professor.
         *
         *     Questions that failed deterministic validation are never offered (ADR-032),
         *     and ``total`` counts only reviewable ones, so a completed pass reads as
         *     ``remaining == 0`` rather than stalling on questions the queue excludes.
         */
        get: operations["review_queue_api_questions_review_queue_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/questions/{question_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Question
         * @description One question with its validation report, judge evaluation and provenance.
         */
        get: operations["get_question_api_questions__question_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/questions/{question_id}/copies/{ordinal}/regenerate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Regenerate Figure Copy
         * @description Replace one copy of a computed-figure question by its program at a new seed (ADR-080).
         *
         *     No model call: the stored program runs again. A copy a student was served is kept.
         */
        post: operations["regenerate_figure_copy_api_questions__question_id__copies__ordinal__regenerate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/generation-runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Start Generation Run
         * @description Queue a run of one target kind, or with ``dry_run`` plan it for free.
         *
         *     Everything that can be refused is checked before the ``202``, as on the old routes.
         */
        post: operations["start_generation_run_api_generation_runs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/questions/{question_id}/review": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Create Review
         * @description Record a professor verdict and the cell it lands in (ADR-037).
         *
         *     No model call, except that an edit changing the figure is judged again (ADR-080) once
         *     its outcome is recorded; without a configured model that step is skipped.
         */
        post: operations["create_review_api_questions__question_id__review_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/reviews": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Reviews
         * @description The professor's review history, newest first.
         */
        get: operations["list_reviews_api_reviews_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/reviews/stats": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Review Stats
         * @description Decision totals and the rejection-reason distribution.
         */
        get: operations["review_stats_api_reviews_stats_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/instructions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Instructions
         * @description Every built question type, with the instruction its generator receives now.
         */
        get: operations["list_instructions_api_instructions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/guidelines": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Guidelines
         * @description The course subject's pending and active guidelines, oldest first.
         */
        get: operations["list_guidelines_api_guidelines_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/guidelines/{guideline_id}/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Confirm
         * @description The professor vouches for a guideline: it is sent from the next generation.
         *
         *     An output-contract guideline stays refused even when confirmed.
         */
        post: operations["confirm_api_guidelines__guideline_id__confirm_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/guidelines/{guideline_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Delete
         * @description Retire a guideline: never sent again, and the distiller no longer sees it.
         */
        delete: operations["delete_api_guidelines__guideline_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/judge-prompts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Judge Prompts
         * @description All four judges of this course's subject: the text each runs and the text it shipped with.
         */
        get: operations["list_judge_prompts_api_judge_prompts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/judge-prompts/stats": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Judge Stats
         * @description Agreement per judge and trust per style under the panel in force now.
         *
         *     Styles are this course's; the learning pause is the subject's, because a rewrite renames
         *     the panel for every course that shares these judges.
         */
        get: operations["judge_stats_api_judge_prompts_stats_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/judge-prompts/{metric}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Save Judge Prompt
         * @description Replace one judge's system prompt, and re-name the panel.
         *
         *     Existing evaluations are left alone. Re-judging the bank under the new prompt
         *     is a separate, explicit act (ADR-030) -- rewriting stored verdicts here would
         *     destroy the very pairs the repair is supposed to be scored against.
         */
        put: operations["save_judge_prompt_api_judge_prompts__metric__put"];
        post?: never;
        /**
         * Revert Judge Prompt
         * @description Drop one override so the judge runs its shipped prompt again.
         */
        delete: operations["revert_judge_prompt_api_judge_prompts__metric__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/judge-prompts/{metric}/refresh": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Refresh
         * @description Re-learn one judge's prompt from the questions it got wrong (ADR-039).
         *
         *     Manual, as the generator's retired refresh was (m5 moved it to guidelines). Reads only
         *     the disagreements this judge is named in, minus the held-out third, so the
         *     reserved questions stay available to score the result.
         */
        post: operations["refresh_api_judge_prompts__metric__refresh_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/judges/scorecard": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Judge Scorecard
         * @description Agreement, κ, Wilson 95% range, misses, false alarms, flag rate, retries and drops.
         */
        get: operations["judge_scorecard_api_judges_scorecard_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/calibration/results": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Calibration Results
         * @description Judge/professor agreement over the course's reviewed, judged questions.
         */
        get: operations["calibration_results_api_calibration_results_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/calibration/pairs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Calibration Pairs
         * @description The questions behind the figures, so a rate can be checked against rows.
         */
        get: operations["calibration_pairs_api_calibration_pairs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/calibration/quadrant": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Calibration Quadrant
         * @description The four-cell breakdown per question type, with the questions in each.
         *
         *     ``rubric_version`` narrows the pairs to one judge. Without it the response
         *     reports every version it drew on, so a figure spanning two judges is
         *     visible rather than implied.
         */
        get: operations["calibration_quadrant_api_calibration_quadrant_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/calibration/trend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Agreement Trend
         * @description Agreement per judge panel, in the order the panels ran (ADR-041).
         *
         *     The measurement that can falsify ADR-039: a judge rewriting itself from its
         *     own mistakes is assumed to converge on the professor, and this is what says
         *     whether it did. Read-only, and built from the frozen ``review_outcomes``
         *     rows rather than from the live evaluations, which a re-judge overwrites.
         */
        get: operations["agreement_trend_api_calibration_trend_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/coverage": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Coverage
         * @description The subtopic x difficulty grid over approved questions.
         *
         *     Without ``set_version_id`` this is the live bank -- what to generate next.
         *     With one it is that frozen set -- what a training run would actually serve.
         */
        get: operations["coverage_api_coverage_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/question-sets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Question Sets */
        get: operations["list_question_sets_api_question_sets_get"];
        put?: never;
        /**
         * Create Set
         * @description Freeze every approved question of the course's approved curriculum under a name.
         */
        post: operations["create_set_api_question_sets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/question-sets/taxonomy-links": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Taxonomy Links
         * @description Every taxonomy in the course with its classroom link's current snapshot, if any.
         *
         *     One call for the whole list, so the Classrooms page does not ask once per taxonomy.
         */
        get: operations["list_taxonomy_links_api_question_sets_taxonomy_links_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/question-sets/taxonomy/{curriculum_version_id}/sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Sync Taxonomy Set
         * @description Freeze this taxonomy's approved questions and point its classroom link at them.
         *
         *     Each taxonomy has its own stable link (``/students/join?taxonomy={id}``), so
         *     any taxonomy can be taught, not only the selected one.
         */
        post: operations["sync_taxonomy_set_api_question_sets_taxonomy__curriculum_version_id__sync_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/chunks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Chunks
         * @description A book's current chunks in reading order, or just those covering one page.
         */
        get: operations["list_chunks_api_chunks_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/chunks/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Search Chunks
         * @description Rank the course's current chunks for a query or a subtopic. Exactly one is required.
         *
         *     Embeds any chunk still missing a vector in the configured model first.
         */
        get: operations["search_chunks_api_chunks_search_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/chunks/outline": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Chunk Outline
         * @description A book's current chunks without their text, each with the questions it has produced.
         *
         *     What a chunk picker lists; grouping by heading is the client's (ADR-066).
         */
        get: operations["chunk_outline_api_chunks_outline_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/chunks/{chunk_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Chunk
         * @description One chunk of any version: its text plus the citation that makes it traceable.
         */
        get: operations["get_chunk_api_chunks__chunk_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/styles": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Styles
         * @description The styles of the course's subject and the course's own; another ``subject``'s library.
         */
        get: operations["list_styles_api_styles_get"];
        put?: never;
        /**
         * Create Course Style
         * @description Add a style to this course only. It must pass the library's CI checks.
         */
        post: operations["create_course_style_api_styles_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/styles/{style_id}/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Export Style
         * @description One style as a library file, ready for ``styles/<subject>/<id>.yaml`` in a PR.
         */
        get: operations["export_style_api_styles__style_id__export_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/setup/suggest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Suggest
         * @description AI-suggested styles per subtopic and a target per cell. Persists nothing.
         */
        post: operations["suggest_api_setup_suggest_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/setup": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Current Setup
         * @description The newest saved setup of a taxonomy, with its newest round; ``setup`` is null if none.
         */
        get: operations["current_setup_api_setup_get"];
        put?: never;
        /**
         * Save Setup
         * @description Save the approved setup and, unless ``generate`` is false, start a round in the
         *     background.
         */
        post: operations["save_setup_api_setup_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/question-visibility": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Question Visibility
         * @description Approved and hidden questions per style and type, and per subtopic of one taxonomy, so
         *     turning a style or type off can say how many questions it would hide (ADR-070).
         */
        get: operations["question_visibility_api_question_visibility_get"];
        put?: never;
        /**
         * Set Question Visibility
         * @description Hide the course's approved questions in some styles or types from students, or show
         *     hidden ones again; course-wide or in one subtopic. Never a reject (ADR-070).
         */
        post: operations["set_question_visibility_api_question_visibility_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/rounds/{round_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Round
         * @description One round's status and progress counters.
         */
        get: operations["get_round_api_rounds__round_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/custom-judges": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Custom Judges
         * @description Every custom judge of a taxonomy, enabled or not, oldest first.
         */
        get: operations["list_custom_judges_api_custom_judges_get"];
        put?: never;
        /**
         * Create Custom Judge
         * @description Add a rule. A ``pattern`` rule must carry a compilable ``pattern``.
         */
        post: operations["create_custom_judge_api_custom_judges_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/custom-judges/{judge_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Update Custom Judge
         * @description Change a rule's text, kind, pattern, or enabled flag.
         */
        patch: operations["update_custom_judge_api_custom_judges__judge_id__patch"];
        trace?: never;
    };
    "/api/jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Jobs
         * @description Recent and running jobs of the request's course, newest first.
         */
        get: operations["list_jobs_api_jobs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/jobs/{job_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Cancel Job
         * @description Stop a queued or running job. A queued one ends now; a running one after its question.
         *
         *     Judge runs cannot be stopped: the provider runs a submitted batch to the end.
         */
        post: operations["cancel_job_api_jobs__job_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/jobs/{job_id}/retry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Retry Job
         * @description Start a new job for what this one did not finish (see ``retry_label``).
         *
         *     Takes no embedder: building one makes a provider client, which a bulk or judge retry
         *     never needs. A coverage retry's job builds the default one when it runs.
         */
        post: operations["retry_job_api_jobs__job_id__retry_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read Settings */
        get: operations["read_settings_api_settings_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/settings/route": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Set Route
         * @description Make a provider the default every role follows unless it names its own.
         *
         *     No Test is asked for, unlike a role save: the provider was tested when it was set up, and
         *     switching back is one click. A provider without a URL and key is refused, OpenRouter aside.
         */
        put: operations["set_route_api_settings_route_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/settings/providers/{provider}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Save Provider Settings
         * @description Save a provider's URL, key and default model, after one test call proves they work.
         *
         *     Nothing is saved when the call fails; the provider's own message comes back instead.
         */
        put: operations["save_provider_settings_api_settings_providers__provider__put"];
        post?: never;
        /**
         * Reset Provider Settings
         * @description Forget a provider's saved values; whatever ``.env`` has for it applies again.
         */
        delete: operations["reset_provider_settings_api_settings_providers__provider__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/settings/models": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Provider Models
         * @description The provider's model ids for the picker; any other id can still be typed.
         *
         *     Azure lists deployments only through its management API, so it has no list here.
         */
        get: operations["provider_models_api_settings_models_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/settings/{role}/test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Test Settings
         * @description One minimal call with the candidate configuration. Saves nothing.
         */
        post: operations["test_settings_api_settings__role__test_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/settings/{role}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Save Settings */
        put: operations["save_settings_api_settings__role__put"];
        post?: never;
        /**
         * Reset Settings
         * @description Use ``.env`` for every value again. For embeddings on another model, via a switch.
         */
        delete: operations["reset_settings_api_settings__role__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/tutorial-recipes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Recipes
         * @description The course subject's library recipes, then the course's own (recipe builder, ids
         *     ``exp.``), with the taxonomy's decisions when ``curriculum_version_id`` is given.
         */
        get: operations["list_recipes_api_tutorial_recipes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/tutorial-recipes/{recipe_id}/decision": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Decide
         * @description Approve or reject a recipe for a taxonomy: its bank blocks there follow, and so do the
         *     blocks it makes later. Rejected blocks are hidden; only approved ones are frozen.
         */
        put: operations["decide_api_tutorial_recipes__recipe_id__decision_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/tutorial-blocks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Blocks
         * @description A subtopic's or a taxonomy's bank blocks, newest first, optionally of one recipe.
         *
         *     Rejected blocks are hidden, and so are the copies frozen with a question set.
         */
        get: operations["list_blocks_api_tutorial_blocks_get"];
        put?: never;
        /**
         * Create Block
         * @description Generate one block. A block that stayed invalid comes back ``failed`` with ``error``.
         */
        post: operations["create_block_api_tutorial_blocks_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/tutorial-pregeneration": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Pregenerate
         * @description Queue every block the taxonomy's bank is missing, or with ``dry_run`` price it for free.
         *
         *     Progress and the outcome are in ``GET /api/jobs``, like a generation run.
         */
        post: operations["pregenerate_api_tutorial_pregeneration_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/tutorial-blocks/{block_id}/retire": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Retire Block
         * @description Stop showing one bank block: it is rejected and hidden, and its recipe is not written
         *     again for that subtopic and level by live generation. Copies frozen with a set and failed
         *     blocks cannot be retired.
         */
        put: operations["retire_block_api_tutorial_blocks__block_id__retire_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/experimental/recipes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Recipes */
        get: operations["list_recipes_api_experimental_recipes_get"];
        put?: never;
        /** Create */
        post: operations["create_api_experimental_recipes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/experimental/recipes/draft": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Draft
         * @description Draft a recipe from the professor's words, or revise ``current_yaml``. Saves nothing.
         */
        post: operations["draft_api_experimental_recipes_draft_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/experimental/recipes/try": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Try Recipe
         * @description Write one block of the recipe for a subtopic, without saving the block or the recipe.
         */
        post: operations["try_recipe_api_experimental_recipes_try_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/experimental/recipes/{row_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Update */
        put: operations["update_api_experimental_recipes__row_id__put"];
        post?: never;
        /** Delete */
        delete: operations["delete_api_experimental_recipes__row_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/agent": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Run Agent
         * @description Run the agent on an AG-UI ``RunAgentInput`` and stream its events back.
         */
        post: operations["run_agent_api_agent_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/agent/threads": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Threads
         * @description The professor's chats in this course, most recently used first.
         */
        get: operations["list_threads_api_agent_threads_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/agent/threads/{thread_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Thread */
        get: operations["get_thread_api_agent_threads__thread_id__get"];
        /**
         * Save Thread
         * @description Create the chat or replace its messages; the panel saves after every run.
         */
        put: operations["save_thread_api_agent_threads__thread_id__put"];
        post?: never;
        /** Delete Thread */
        delete: operations["delete_thread_api_agent_threads__thread_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/quizzes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Quizzes */
        get: operations["list_quizzes_api_quizzes_get"];
        put?: never;
        /** Create Quiz */
        post: operations["create_quiz_api_quizzes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/quizzes/{quiz_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Quiz */
        get: operations["get_quiz_api_quizzes__quiz_id__get"];
        put?: never;
        post?: never;
        /** Delete Quiz */
        delete: operations["delete_quiz_api_quizzes__quiz_id__delete"];
        options?: never;
        head?: never;
        /** Update Quiz */
        patch: operations["update_quiz_api_quizzes__quiz_id__patch"];
        trace?: never;
    };
    "/api/quizzes/{quiz_id}/publish": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Publish Quiz */
        post: operations["publish_quiz_api_quizzes__quiz_id__publish_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/quizzes/{quiz_id}/unpublish": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Unpublish Quiz */
        post: operations["unpublish_quiz_api_quizzes__quiz_id__unpublish_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/quizzes/{quiz_id}/questions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Add Questions */
        post: operations["add_questions_api_quizzes__quiz_id__questions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/quizzes/{quiz_id}/questions/{quiz_question_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Update Question */
        put: operations["update_question_api_quizzes__quiz_id__questions__quiz_question_id__put"];
        post?: never;
        /** Delete Question */
        delete: operations["delete_question_api_quizzes__quiz_id__questions__quiz_question_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/{course_id}/study/participants.csv": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Export Participants
         * @description One row per participant: code, arm, signup and step completion times. No identifiers.
         */
        get: operations["export_participants_api_courses__course_id__study_participants_csv_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/{course_id}/study/responses.csv": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Export Responses
         * @description Every pre-test, post-test and static-practice answer, retakes included.
         */
        get: operations["export_responses_api_courses__course_id__study_responses_csv_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/{course_id}/study/adaptive-practice.csv": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Export Adaptive Practice
         * @description Every question the adaptive arm's participants were served, with mastery before/after.
         */
        get: operations["export_adaptive_practice_api_courses__course_id__study_adaptive_practice_csv_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/{course_id}/study/tutorial-views.csv": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Export Tutorial Views
         * @description Every tutorial block the adaptive arm's participants were shown (adaptive feedback).
         */
        get: operations["export_tutorial_views_api_courses__course_id__study_tutorial_views_csv_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/question-sets/prod": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Prod Classroom
         * @description The current production classroom snapshot behind the stable join link.
         */
        get: operations["get_prod_classroom_api_question_sets_prod_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/question-sets/taxonomy/{curriculum_version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Taxonomy Classroom
         * @description The snapshot behind a taxonomy's classroom link; public, like the join page.
         *
         *     404 until the professor has created the link for this taxonomy.
         */
        get: operations["get_taxonomy_classroom_api_question_sets_taxonomy__curriculum_version_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/question-sets/{set_version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Question Set
         * @description One frozen set, public so an anonymous join link can describe itself.
         */
        get: operations["get_question_set_api_question_sets__set_version_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/question-sets/{set_version_id}/syllabus": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Classroom Syllabus
         * @description The classroom's topics, for Learn on one topic (ADR-085).
         *
         *     Public like the join lobby. With the learner's token, each topic carries their mastery.
         *     Subtopics are not listed: within a topic the engine picks them by weakness. A topic is
         *     available when the set can serve one of its subtopics, or when the classroom writes
         *     questions live and the setup has a style approved for one.
         */
        get: operations["classroom_syllabus_api_question_sets__set_version_id__syllabus_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/students": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Students
         * @description One page of the roster, filtered server-side (ADR-041 keeps it read-only).
         *
         *     The score, answered and activity filters run off one grouped pass over the
         *     attempt table -- :meth:`StudentAttemptRepository.stats_by_student` -- rather
         *     than a progress fetch per learner, so the cost no longer grows with the
         *     cohort. ``total`` is the count *after* filtering, so the client can size its
         *     page controls.
         *
         *     ``curriculum_version_id`` narrows to students with at least one session on a
         *     set built from that taxonomy (see
         *     :meth:`TrainingSessionRepository.student_ids_for_curriculum_version`) -- a
         *     student is never tagged with a taxonomy directly, only a frozen set is.
         *
         *     ``sort``/``order`` order the whole matched set before it is paged, so a
         *     sorted column is sorted across pages, not just within one.
         */
        get: operations["list_students_api_students_get"];
        put?: never;
        /**
         * Create Student
         * @description Enrol a learner.
         *
         *     Takes a name and a contact email. Names are unique because the picker is by
         *     name, so a duplicate would attach one learner's mastery to another. That is
         *     reported as a rule violation rather than left to surface as a database error.
         *     The email is validated for shape only and not required to be distinct.
         *
         *     The response carries the learner's ``resume_token``: the browser that
         *     enrolled them stores it and presents it to ``POST /students/resume`` to come
         *     back as the same learner instead of colliding on the unique name.
         *
         *     In header mode a gateway user has one learner here, with their gateway email: enrolling
         *     again returns it (ADR-106). Their study learner is separate, so study practice stays clean.
         */
        post: operations["create_student_api_students_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/students/class-summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Class Summary
         * @description Cohort-wide figures for the roster's aggregate cards.
         *
         *     Independent of which roster page is open: the class trend graph and the
         *     weakness heatmap are about the whole class, so they get their own request
         *     instead of being rebuilt from whatever page of learners happens to be loaded.
         *
         *     ``curriculum_version_id``, when given, scopes both the trend and the
         *     heatmap to that taxonomy -- the same filter the roster's own dropdown
         *     applies to the student list (see :func:`list_students`).
         */
        get: operations["class_summary_api_students_class_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/students/resume": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Resume Student
         * @description Recognise a returning browser by its stored token (ADR-041).
         *
         *     Public, like enrolment: students have no login. An unknown token is a 404 so
         *     the caller can drop its stale copy and fall back to enrolling; a known token
         *     returns the learner, plus their one unfinished run if there is one -- against
         *     *any* classroom set, not only this link's, because a student runs a single
         *     session at a time (see :func:`start_training_session`) and the join screen has
         *     to be able to send them back to it whichever link they arrive on.
         */
        post: operations["resume_student_api_students_resume_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/students/{student_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Student */
        get: operations["get_student_api_students__student_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/students/{student_id}/progress": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Student Progress
         * @description Measured mastery, weakness and history for one learner (instructor view).
         */
        get: operations["student_progress_api_students__student_id__progress_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/training-sessions/{training_session_id}/progress": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Training Session Progress
         * @description The learner's own progress, for the student page.
         *
         *     Keyed by the run, like every other student-page call (``/next``, ``/answer``): the student
         *     has no instructor login, so ``/students/{id}/progress`` answered 401 and the page's progress
         *     sidebar never loaded.
         */
        get: operations["training_session_progress_api_training_sessions__training_session_id__progress_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/training-sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Training Sessions */
        get: operations["list_training_sessions_api_training_sessions_get"];
        put?: never;
        /**
         * Start Training Session
         * @description Begin a run for one student against one frozen question set (ADR-036).
         *
         *     The seed is generated here and stored, which is what makes the run
         *     replayable: every roulette draw derives from it and the question's position.
         *
         *     A learner may hold only one unfinished session at a time. A second is
         *     refused with :class:`ActiveSessionExistsError` rather than created, because
         *     two attempt streams folding scores into the same per-student BKT state
         *     corrupt the mastery estimate (ADR-041) -- and an accidental double-join (a
         *     second tab, a re-followed link) is a routine event, not an edge case. The
         *     client recovers by resuming the session the error names.
         *
         *     Only the learner holding the token may start a run, and only for themselves (ADR-060).
         */
        post: operations["start_training_session_api_training_sessions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/training-sessions/{training_session_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Training Session */
        get: operations["get_training_session_api_training_sessions__training_session_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/training-sessions/{training_session_id}/next": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Next Question
         * @description Serve the next question.
         *
         *     Not idempotent in the HTTP sense -- it writes an attempt row and lowers the
         *     served question's priority -- but it *is* idempotent while a question is
         *     outstanding: asking again returns the same one rather than drawing another.
         *     A GET is still the honest verb, because what a client wants here is the
         *     session's current question.
         *
         *     When the bank has nothing new for this student, a question is generated live
         *     (:mod:`app.generation.live`) and this answers ``question_generating`` until it is ready;
         *     the client keeps polling.
         */
        get: operations["next_question_api_training_sessions__training_session_id__next_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/training-sessions/{training_session_id}/live-question": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Request Live Question
         * @description ``/next``, but generate even right after a failed attempt: the student asked to retry.
         */
        post: operations["request_live_question_api_training_sessions__training_session_id__live_question_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/attempts/{attempt_id}/answer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Answer Attempt
         * @description Score a submitted answer and fold it into the student's state.
         */
        post: operations["answer_attempt_api_attempts__attempt_id__answer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/attempts/{attempt_id}/run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Run Attempt Code
         * @description Run the student's program for an open Python code question; nothing is scored.
         */
        post: operations["run_attempt_code_api_attempts__attempt_id__run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/attempts/{attempt_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Attempt */
        get: operations["get_attempt_api_attempts__attempt_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/attempts/{attempt_id}/review": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Review Attempt
         * @description The answered question with its answer key, for the student's result card.
         *
         *     Only once *this* attempt has been answered: before that the key would answer the question
         *     being asked. The student page used the instructor-only ``/questions/{id}`` and never got past
         *     "Loading the correct answer".
         */
        get: operations["review_attempt_api_attempts__attempt_id__review_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/training-sessions/{training_session_id}/end": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** End Training Session */
        post: operations["end_training_session_api_training_sessions__training_session_id__end_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/{course_id}/signup": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Signup
         * @description Create the participant's account, draw their practice arm, and log them in.
         */
        post: operations["signup_api_study__course_id__signup_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/{course_id}/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Login */
        post: operations["login_api_study__course_id__login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/{course_id}/password/forgot": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Forgot Password
         * @description Email a reset link if the address has an account here; 202 either way.
         */
        post: operations["forgot_password_api_study__course_id__password_forgot_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/{course_id}/password/reset": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Reset Password
         * @description Set a new password from an emailed link, end every other login, and log in here.
         */
        post: operations["reset_password_api_study__course_id__password_reset_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/{course_id}/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Logout */
        post: operations["logout_api_study__course_id__logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/{course_id}/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Me
         * @description The logged-in participant; 401 ``study_login_required`` otherwise.
         */
        get: operations["me_api_study__course_id__me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/{course_id}/join": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Join
         * @description Header mode: join this course's study (201), or the existing participant (200).
         */
        post: operations["join_api_study__course_id__join_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/{course_id}/profile": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Update Profile
         * @description Header mode: change the name the participant is shown by.
         */
        put: operations["update_profile_api_study__course_id__profile_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/{course_id}/steps/{step}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /** Set Step */
        put: operations["set_step_api_study__course_id__steps__step__put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/{course_id}/learner": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Learner
         * @description The classroom learner the adaptive arm trains as, enrolled on first call.
         */
        post: operations["learner_api_study__course_id__learner_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/study/mine": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Mine
         * @description Header mode: every study this gateway user has joined (empty when none).
         */
        get: operations["mine_api_study_mine_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/student-quizzes/courses/{course_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Student Quiz List */
        get: operations["student_quiz_list_api_student_quizzes_courses__course_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/student-quizzes/{quiz_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Student Quiz */
        get: operations["student_quiz_api_student_quizzes__quiz_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/student-quizzes/{quiz_id}/topics/{topic_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Student Topic */
        get: operations["student_topic_api_student_quizzes__quiz_id__topics__topic_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/student-quizzes/{quiz_id}/questions/{quiz_question_id}/answer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Answer Question
         * @description Mark one answer. A study quiz's answer is always recorded for the participant (ADR-091);
         *     on the pre-test and post-test the mark is stored but not shown (ADR-106).
         */
        post: operations["answer_question_api_student_quizzes__quiz_id__questions__quiz_question_id__answer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/student-quizzes/{quiz_id}/questions/{quiz_question_id}/run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Run Question Code */
        post: operations["run_question_code_api_student_quizzes__quiz_id__questions__quiz_question_id__run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/figures/{course_id}/{name}.svg": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Figure */
        get: operations["get_figure_api_figures__course_id___name__svg_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/evaluation/rerun-preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Rerun Preview
         * @description What "Run judges" would do now: how many questions, or why it can't run.
         */
        get: operations["rerun_preview_api_evaluation_rerun_preview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/evaluation/batch-runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Batch Runs
         * @description The course's recent re-runs, newest first.
         */
        get: operations["list_batch_runs_api_evaluation_batch_runs_get"];
        put?: never;
        /**
         * Submit Batch Run
         * @description Submit the eligible question bank for re-judging.
         *
         *     202 rather than 201: the run is accepted, not finished. Nothing has been
         *     evaluated when this returns, and results appear only after a poll.
         */
        post: operations["submit_batch_run_api_evaluation_batch_runs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/evaluation/batch-runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Batch Run
         * @description One re-run's stored status, without contacting the provider.
         */
        get: operations["get_batch_run_api_evaluation_batch_runs__run_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/evaluation/batch-runs/{run_id}/poll": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Poll Batch Run
         * @description Ask the provider about a run and record whatever has finished.
         *
         *     Idempotent. Polling a run whose results are already recorded reports them as
         *     ``already_recorded`` and writes nothing.
         */
        post: operations["poll_batch_run_api_evaluation_batch_runs__run_id__poll_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/questions/{question_id}/evaluations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Question Evaluations
         * @description Every evaluation this question has received, newest first.
         *
         *     The newest row is flagged ``is_current`` because it is what
         *     ``questions.pedagogical_eval_json`` holds; the older rows are what the judge
         *     said before, retained rather than overwritten.
         */
        get: operations["question_evaluations_api_questions__question_id__evaluations_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** ActivityEventOut */
        ActivityEventOut: {
            /** Kind */
            kind: string;
            /** Text */
            text: string;
            /**
             * At
             * Format: date-time
             */
            at: string;
            /** Course Id */
            course_id: number | null;
            /** Course Name */
            course_name: string | null;
        };
        /** AddQuizQuestionsRequest */
        AddQuizQuestionsRequest: {
            /** Questions */
            questions: components["schemas"]["QuizQuestionIn"][];
        };
        /**
         * AgentThreadListResponse
         * @description The professor's chats in this course, most recently used first.
         */
        AgentThreadListResponse: {
            /** Threads */
            threads: components["schemas"]["AgentThreadSummary"][];
        };
        /** AgentThreadOut */
        AgentThreadOut: {
            /** Id */
            id: string;
            /** Title */
            title: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Messages */
            messages: {
                [key: string]: unknown;
            }[];
        };
        /** AgentThreadSave */
        AgentThreadSave: {
            /** Messages */
            messages: {
                [key: string]: unknown;
            }[];
        };
        /** AgentThreadSummary */
        AgentThreadSummary: {
            /** Id */
            id: string;
            /** Title */
            title: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
        };
        /**
         * AgreementTrendResponse
         * @description Agreement panel by panel, oldest first (ADR-041).
         */
        AgreementTrendResponse: {
            /** Points */
            points: components["schemas"]["TrendPointOut"][];
            /** Total */
            total: number;
            /** Improved */
            improved: boolean | null;
            /** Min Panel Sample */
            min_panel_sample: number;
        };
        /** AnswerRequest */
        AnswerRequest: {
            /**
             * Answer
             * @default
             */
            answer: string;
        };
        /**
         * AnsweredOut
         * @description What one submitted answer was worth, and what it moved.
         */
        AnsweredOut: {
            /** Training Session Id */
            training_session_id: number;
            /** Attempt Id */
            attempt_id: number;
            /** Question Id */
            question_id: number;
            /** Score */
            score: number;
            /** Passed Tests */
            passed_tests: number | null;
            /** Total Tests */
            total_tests: number | null;
            /** Detail */
            detail: string | null;
            /** Mastery Before */
            mastery_before: number | null;
            /** Mastery After */
            mastery_after: number | null;
            /** Tutorial Blocks */
            tutorial_blocks?: components["schemas"]["StudentTutorialBlockOut"][];
        };
        /**
         * AssessmentCatalogResponse
         * @description What a course can assess: the registry option D's course creation reads.
         */
        AssessmentCatalogResponse: {
            /** Capabilities */
            capabilities: components["schemas"]["CapabilityOut"][];
            /** Question Types */
            question_types: components["schemas"]["QuestionTypeOut"][];
            /** Groups */
            groups: components["schemas"]["QuestionTypeGroupOut"][];
            /** Subjects */
            subjects: components["schemas"]["SubjectPresetOut"][];
            /** Blueprint Groups */
            blueprint_groups?: components["schemas"]["BlueprintGroupOut"][];
        };
        /**
         * AttemptOut
         * @description One question served to a student, answered or not.
         */
        AttemptOut: {
            /** Id */
            id: number;
            /** Session Id */
            session_id: number;
            /** Ordinal */
            ordinal: number;
            /** Question Id */
            question_id: number;
            question_type: components["schemas"]["QuestionType"] | null;
            /** Subtopic Id */
            subtopic_id: number | null;
            requested_difficulty: components["schemas"]["Difficulty"];
            served_difficulty: components["schemas"]["Difficulty"];
            /** Score */
            score: number | null;
            /** Passed Tests */
            passed_tests: number | null;
            /** Total Tests */
            total_tests: number | null;
            /** Answer */
            answer: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Answered At */
            answered_at: string | null;
            /** Mastery Before */
            mastery_before?: number | null;
            /** Mastery After */
            mastery_after?: number | null;
        };
        /** AuthModeOut */
        AuthModeOut: {
            /**
             * Mode
             * @enum {string}
             */
            mode: "password" | "header";
            /** Logout Url */
            logout_url: string | null;
        };
        /** BatchRunListResponse */
        BatchRunListResponse: {
            /** Runs */
            runs: components["schemas"]["JudgeBatchRunOut"][];
            /** Total */
            total: number;
        };
        /**
         * BlueprintGroupOut
         * @description A heading of the blueprint catalog, with its blueprints in catalog order.
         */
        BlueprintGroupOut: {
            /**
             * Id
             * @enum {string}
             */
            id: "quick" | "code" | "maths" | "visual" | "programmatic";
            /** Title */
            title: string;
            /** Hint */
            hint: string;
            /** Blueprints */
            blueprints: components["schemas"]["BlueprintOut"][];
        };
        /**
         * BlueprintOut
         * @description One registered question blueprint (ADR-086): what the student reads and answers with.
         */
        BlueprintOut: {
            /** Id */
            id: string;
            /** Label */
            label: string;
            /**
             * Group
             * @enum {string}
             */
            group: "quick" | "code" | "maths" | "visual" | "programmatic";
            /**
             * Stimulus
             * @enum {string}
             */
            stimulus: "none" | "code" | "diagram" | "chart" | "table" | "svg";
            /**
             * Response
             * @enum {string}
             */
            response: "multiple_choice" | "multiple_select" | "true_false" | "short_text" | "numeric" | "equation" | "ordering" | "code_editor";
            /**
             * Mode
             * @enum {string}
             */
            mode: "direct" | "programmatic";
            /** When To Use */
            when_to_use: string;
            /** Verified By */
            verified_by: string;
            /** Offerable */
            offerable: boolean;
        };
        /** Body_auth_cookie_login_api_auth_login_post */
        Body_auth_cookie_login_api_auth_login_post: {
            /** Grant Type */
            grant_type?: string | null;
            /** Username */
            username: string;
            /**
             * Password
             * Format: password
             */
            password: string;
            /**
             * Scope
             * @default
             */
            scope: string;
            /** Client Id */
            client_id?: string | null;
            /**
             * Client Secret
             * Format: password
             */
            client_secret?: string | null;
        };
        /** Body_import_book_api_books_post */
        Body_import_book_api_books_post: {
            /** File */
            file: string;
            /**
             * Title
             * @default
             */
            title: string;
        };
        /** Body_import_book_version_api_books__book_id__versions_post */
        Body_import_book_version_api_books__book_id__versions_post: {
            /** File */
            file: string;
        };
        /** Body_import_taxonomy_api_curriculum_versions_post */
        Body_import_taxonomy_api_curriculum_versions_post: {
            /** File */
            file: string;
        };
        /** Body_reset_forgot_password_api_auth_forgot_password_post */
        Body_reset_forgot_password_api_auth_forgot_password_post: {
            /**
             * Email
             * Format: email
             */
            email: string;
        };
        /** Body_reset_reset_password_api_auth_reset_password_post */
        Body_reset_reset_password_api_auth_reset_password_post: {
            /** Token */
            token: string;
            /** Password */
            password: string;
        };
        /** Body_verify_request_token_api_auth_request_verify_token_post */
        Body_verify_request_token_api_auth_request_verify_token_post: {
            /**
             * Email
             * Format: email
             */
            email: string;
        };
        /** Body_verify_verify_api_auth_verify_post */
        Body_verify_verify_api_auth_verify_post: {
            /** Token */
            token: string;
        };
        /**
         * BookDeletion
         * @description What a completed delete removed, and what it cost.
         */
        BookDeletion: {
            /** Deleted Book Id */
            deleted_book_id: number;
            /** Stranded Question Count */
            stranded_question_count: number;
        };
        /**
         * BookDetail
         * @description One book with its chunk count and import warnings.
         */
        BookDetail: {
            book: components["schemas"]["BookSummary"];
            /**
             * Chunk Count
             * @default 0
             */
            chunk_count: number;
            /** Current Version */
            current_version?: number | null;
            /** Warnings */
            warnings: components["schemas"]["ExtractionWarning"][];
            /**
             * Grounded Question Count
             * @default 0
             */
            grounded_question_count: number;
        };
        /**
         * BookImportResult
         * @description What a book import job produced: the book, as ``POST /books`` used to return it.
         */
        BookImportResult: {
            book: components["schemas"]["BookSummary"];
        };
        /** BookListResponse */
        BookListResponse: {
            /** Books */
            books: components["schemas"]["BookSummary"][];
            /** Total */
            total: number;
        };
        /**
         * BookMetadataUpdate
         * @description A professor's edit to a book's labels.
         *
         *     Structure is declared by the imported document and is never edited here, so
         *     this carries only what the row is labelled with. An omitted field is left
         *     alone; an empty string clears ``author`` or ``notes``.
         */
        BookMetadataUpdate: {
            /** Title */
            title?: string | null;
            /** Author */
            author?: string | null;
            /** Notes */
            notes?: string | null;
        };
        /**
         * BookStatus
         * @description Lifecycle of an imported textbook.
         *
         *     A book document that fails validation is rejected before any row is written,
         *     so there is no ``FAILED`` state: a book in the database is always one whose
         *     structure validated. ``PARTIAL`` is a success-with-caveats state, used when
         *     the document itself declares defects or low-confidence units, so a professor
         *     is never told a caveated import was clean.
         * @enum {string}
         */
        BookStatus: "imported" | "partial";
        /**
         * BookSummary
         * @description One book, without its structure.
         */
        BookSummary: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Author */
            author: string | null;
            status: components["schemas"]["BookStatus"];
            source_format: components["schemas"]["SourceFormat"];
            /** Original Filename */
            original_filename: string;
            /** Source Filename */
            source_filename: string | null;
            /** Producer */
            producer: string | null;
            /** Page Count */
            page_count: number | null;
            /** File Size Bytes */
            file_size_bytes: number | null;
            /** Notes */
            notes: string | null;
            /** Warning Count */
            warning_count: number;
            /** Defect Count */
            defect_count: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Imported At */
            imported_at: string | null;
            /** Video Id */
            video_id?: string | null;
            video_availability?: components["schemas"]["VideoAvailability"] | null;
            /** Availability Checked At */
            availability_checked_at?: string | null;
        };
        /**
         * CalibrationLabel
         * @description The shared vocabulary the judge gate and the professor verdict project onto.
         *
         *     Lives here rather than in :mod:`app.calibration` because a review outcome is
         *     now *stored* at review time (ADR-037), and persistence may not import a
         *     subsystem.
         * @enum {string}
         */
        CalibrationLabel: "accept" | "needs_review";
        /**
         * CalibrationPairOut
         * @description One counted question: what the judge said, what the professor said.
         *
         *     The evidence behind the rates, kept out of ``CalibrationResultsResponse`` so
         *     that response stays the fixed five-figure summary. Questions excluded from
         *     the measurement do not appear here at all.
         */
        CalibrationPairOut: {
            /** Question Id */
            question_id: number;
            judge: components["schemas"]["CalibrationLabel"];
            professor: components["schemas"]["CalibrationLabel"];
            /** Agrees */
            agrees: boolean;
            cell: components["schemas"]["QuadrantCell"];
            question_type: components["schemas"]["QuestionType"] | null;
            /** Rubric Version */
            rubric_version: string | null;
            /** Held Out */
            held_out: boolean;
            /** Missed Metrics */
            missed_metrics: components["schemas"]["JudgeMetricId"][];
            /** False Alarm Metrics */
            false_alarm_metrics: components["schemas"]["JudgeMetricId"][];
        };
        /** CalibrationPairsResponse */
        CalibrationPairsResponse: {
            /** Pairs */
            pairs: components["schemas"]["CalibrationPairOut"][];
            /** Total */
            total: number;
        };
        /**
         * CalibrationQuadrantResponse
         * @description The four-cell breakdown, whole-corpus and per question type.
         */
        CalibrationQuadrantResponse: {
            overall: components["schemas"]["CalibrationResultsResponse"];
            /** Types */
            types: components["schemas"]["TypeCalibrationOut"][];
            /** Unattributable Metrics */
            unattributable_metrics: components["schemas"]["JudgeMetricId"][];
            /** Held Out Divisor */
            held_out_divisor: number;
        };
        /**
         * CalibrationResultsResponse
         * @description How often the advisory judge agreed with the professor (ADR-029).
         *
         *     Every rate is ``null`` when its denominator is zero, so a client can tell
         *     "no data yet" from "agreed with nothing". ``n`` counts questions, not
         *     reviews, and ``judge_accept_count`` is published so a rate resting on two
         *     questions is not read as a property of the judge.
         */
        CalibrationResultsResponse: {
            /** N */
            n: number;
            /** Judge Accept Count */
            judge_accept_count: number;
            /** Agreement */
            agreement: number | null;
            /** Auto Accept Precision */
            auto_accept_precision: number | null;
            /** Unsafe Auto Accept Rate */
            unsafe_auto_accept_rate: number | null;
            quadrant: components["schemas"]["QuadrantCounts"];
            /** Rubric Versions */
            rubric_versions: string[];
            /** Metrics */
            metrics: components["schemas"]["MetricAgreement"][];
            /** Subtopic Confusions */
            subtopic_confusions: components["schemas"]["SubtopicConfusion"][];
            /** Difficulty Confusions */
            difficulty_confusions: components["schemas"]["DifficultyConfusion"][];
        };
        /** CapabilityOut */
        CapabilityOut: {
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Description */
            description: string;
            /** Deterministic */
            deterministic: boolean;
            /** Built */
            built: boolean;
        };
        /**
         * CellTarget
         * @description How many approved questions one subtopic x difficulty cell should reach.
         *
         *     Hard may be 0 when the lesson teaches one idea. Easy and medium stay at least one.
         */
        CellTarget: {
            /** Subtopic Id */
            subtopic_id: number;
            difficulty: components["schemas"]["Difficulty"];
            /** Target */
            target: number;
        };
        /**
         * CellVisibilityCount
         * @description Questions tagged with one subtopic, at one difficulty, in one style (``None``: no style).
         */
        CellVisibilityCount: {
            /** Subtopic Id */
            subtopic_id: number;
            /** Style Id */
            style_id: string | null;
            difficulty: components["schemas"]["Difficulty"];
            /** Approved */
            approved: number;
            /** Hidden */
            hidden: number;
        };
        /** ChartData */
        ChartData: {
            /** Labels */
            labels?: string[];
            /** Datasets */
            datasets: components["schemas"]["ChartDataset"][];
        };
        /** ChartDataset */
        ChartDataset: {
            /** Label */
            label: string;
            /** Data */
            data: number[] | components["schemas"]["XYPoint"][];
        };
        /** ChartFigure */
        ChartFigure: {
            /** Alt */
            alt: string;
            /**
             * Caption
             * @default
             */
            caption: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "chart";
            chart: components["schemas"]["ChartSpec"];
        };
        /**
         * ChartSpec
         * @description A Chart.js chart as data only: no callbacks, no plugins, no options beyond axis titles.
         */
        ChartSpec: {
            /**
             * Type
             * @enum {string}
             */
            type: "bar" | "line" | "pie" | "doughnut" | "scatter";
            data: components["schemas"]["ChartData"];
            /** X Title */
            x_title?: string | null;
            /** Y Title */
            y_title?: string | null;
        };
        /** ChartStimulus */
        ChartStimulus: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "chart";
            chart: components["schemas"]["ChartSpec"];
            /** Alt */
            alt: string;
            /**
             * Caption
             * @default
             */
            caption: string;
        };
        /**
         * ChunkGenerationSpec
         * @description One chunk's instruction on the spec sheet (ADR-044).
         *
         *     ``easy`` / ``medium`` / ``hard`` are how many questions this chunk should
         *     produce at each difficulty. ``question_types`` is the set they are drawn from,
         *     not one question per format: two medium questions with three formats chosen is
         *     still two questions.
         */
        ChunkGenerationSpec: {
            /** Chunk Id */
            chunk_id: string;
            /**
             * Easy
             * @default 0
             */
            easy: number;
            /**
             * Medium
             * @default 0
             */
            medium: number;
            /**
             * Hard
             * @default 0
             */
            hard: number;
            /** Question Types */
            question_types?: components["schemas"]["QuestionType"][];
        };
        /** ChunkListResponse */
        ChunkListResponse: {
            /** Chunks */
            chunks: components["schemas"]["ChunkOut"][];
            /** Total */
            total: number;
        };
        /**
         * ChunkOut
         * @description One chunk of a book version, with the citation that makes it traceable.
         */
        ChunkOut: {
            /** Id */
            id: string;
            /** Book Id */
            book_id: number;
            /** Book Version */
            book_version: number;
            /** Ordinal */
            ordinal: number;
            /** Page Start */
            page_start: number | null;
            /** Page End */
            page_end: number | null;
            /** Heading Path */
            heading_path: string[];
            /** Citation */
            citation: string;
            /** Text */
            text: string;
        };
        /**
         * ChunkOutlineEntry
         * @description One chunk without its text, and how many questions it has already produced.
         */
        ChunkOutlineEntry: {
            chunk: components["schemas"]["ChunkSummary"];
            /** Existing Question Count */
            existing_question_count: number;
        };
        /**
         * ChunkOutlineResponse
         * @description ``GET /chunks/outline``: a book's current chunks in reading order, for a chunk picker.
         */
        ChunkOutlineResponse: {
            book: components["schemas"]["BookSummary"];
            /** Chunks */
            chunks: components["schemas"]["ChunkOutlineEntry"][];
        };
        /**
         * ChunkSummary
         * @description One chunk's identity and location, without its text.
         */
        ChunkSummary: {
            /** Id */
            id: string;
            /** Book Id */
            book_id: number;
            /** Ordinal */
            ordinal: number;
            /** Page Start */
            page_start: number | null;
            /** Page End */
            page_end: number | null;
            /** Heading Path */
            heading_path: string[];
            /** Label */
            label: string;
            /** Location Label */
            location_label: string | null;
            /** Char Count */
            char_count: number;
        };
        /**
         * ChunksRunTarget
         * @description Questions from chosen chunks: a spec sheet, or one instruction for a whole book.
         */
        ChunksRunTarget: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "chunks";
            /** Chunks */
            chunks?: components["schemas"]["ChunkGenerationSpec"][];
            whole_book?: components["schemas"]["WholeBookSpec"] | null;
            /** Curriculum Version Id */
            curriculum_version_id?: number | null;
            /** Seed */
            seed?: string | null;
        };
        /**
         * ClaimViolation
         * @description Why a generator's taxonomy claim was refused (ADR-032).
         *
         *     Named rather than free text because the retry prompt, the deterministic
         *     check and any later "how does this generator fail?" count all read the same
         *     value. A claim can break more than one rule at once, so these accumulate.
         * @enum {string}
         */
        ClaimViolation: "unknown_topic" | "unknown_subtopics" | "no_subtopic" | "too_many_subtopics" | "foreign_subtopics";
        /**
         * ClassSummaryOut
         * @description Cohort-wide numbers the roster's aggregate cards need, computed over every
         *     learner regardless of which roster page is open.
         */
        ClassSummaryOut: {
            /** Student Count */
            student_count: number;
            /** Measured Students */
            measured_students: number;
            /** Average Score */
            average_score?: number | null;
            /** Scored Attempts */
            scored_attempts?: components["schemas"]["ClassTrendAttemptOut"][];
            /** Weakness Cells */
            weakness_cells?: components["schemas"]["ClassWeaknessCellOut"][];
        };
        /**
         * ClassTrendAttemptOut
         * @description One scored answer, cohort-wide, for the class trend graph.
         */
        ClassTrendAttemptOut: {
            /** Student Id */
            student_id: number;
            /** Score */
            score: number;
            /** Answered At */
            answered_at?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Ordinal */
            ordinal: number;
        };
        /** ClassWeaknessCellOut */
        ClassWeaknessCellOut: {
            /** Subtopic Id */
            subtopic_id: number;
            /** Subtopic Name */
            subtopic_name: string;
            /** Topic Name */
            topic_name: string;
            /** Average Weakness */
            average_weakness: number;
            /** Student Count */
            student_count: number;
            /** Affected */
            affected?: components["schemas"]["ClassWeaknessStudentOut"][];
        };
        /** ClassWeaknessStudentOut */
        ClassWeaknessStudentOut: {
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Weakness */
            weakness: number;
            /** Answered */
            answered: number;
        };
        /**
         * ClassroomSyllabusOut
         * @description A classroom's topics, for Learn on one topic (ADR-085).
         */
        ClassroomSyllabusOut: {
            /** Set Version Id */
            set_version_id: number;
            /** Question Limit */
            question_limit: number;
            /** Topics */
            topics: components["schemas"]["ClassroomTopicOut"][];
        };
        /**
         * ClassroomTopicOut
         * @description One topic a learner can Learn; subtopics stay internal to the engine (ADR-085).
         */
        ClassroomTopicOut: {
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Question Count */
            question_count: number;
            /** Available */
            available: boolean;
            /** Mastery */
            mastery?: number | null;
        };
        /** CodeStimulus */
        CodeStimulus: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "code";
            /**
             * Language
             * @default python
             */
            language: string;
            /** Source */
            source: string;
        };
        /** ComputedFigure */
        ComputedFigure: {
            /** Alt */
            alt: string;
            /**
             * Caption
             * @default
             */
            caption: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "computed";
            /** File */
            file: string;
        };
        /**
         * ConceptConfidence
         * @description How sure the analysis is about a proposed concept or grouping.
         *
         *     A coarse three-value band rather than a number: a model asked for "0.83"
         *     produces a figure with no calibration behind it, whereas high / medium / low
         *     is a judgement it can actually make and a professor can actually act on.
         *     Deliberately distinct from :class:`StructureConfidence`, which is about
         *     *boundaries declared by a book document*, not about instructional analysis.
         * @enum {string}
         */
        ConceptConfidence: "high" | "medium" | "low";
        /**
         * ConfigResponse
         * @description Everything a client needs to render forms without hard-coding enums.
         */
        ConfigResponse: {
            /** App Name */
            app_name: string;
            /** Version */
            version: string;
            /** Environment */
            environment: string;
            /** Llm Configured */
            llm_configured: boolean;
            /** Llm Status */
            llm_status: string;
            /** Llm Model */
            llm_model: string;
            /** Embedding Model */
            embedding_model: string;
            /** Taxonomy Schema Version */
            taxonomy_schema_version: string;
            /** Supported Book Extensions */
            supported_book_extensions: string[];
            /** Max Book Upload Mb */
            max_book_upload_mb: number;
            /** Difficulties */
            difficulties: components["schemas"]["EnumOption"][];
            /** Question Types */
            question_types: components["schemas"]["EnumOption"][];
            /** Question Statuses */
            question_statuses: components["schemas"]["EnumOption"][];
            /** Review Decisions */
            review_decisions: components["schemas"]["EnumOption"][];
            /** Rejection Reasons */
            rejection_reasons: components["schemas"]["EnumOption"][];
            /** Judge Calls Per Question */
            judge_calls_per_question: number;
        };
        /**
         * CountsResponse
         * @description Dashboard counts, one per section.
         */
        CountsResponse: {
            /** Books */
            books: number;
            /** Curriculum Versions */
            curriculum_versions: number;
            /** Questions */
            questions: number;
            /** Reviews */
            reviews: number;
            /** Learned Instructions */
            learned_instructions: number;
            /** Students */
            students: number;
        };
        /** CourseCreate */
        CourseCreate: {
            /** Name */
            name: string;
            /** Description */
            description?: string | null;
            /** Subject */
            subject?: string | null;
            /** Question Types */
            question_types?: string[] | null;
            /** Allowed Blueprints */
            allowed_blueprints?: string[] | null;
        };
        /** CourseListResponse */
        CourseListResponse: {
            /** Courses */
            courses: components["schemas"]["CourseOut"][];
        };
        /**
         * CourseOut
         * @description One course, with how much has been built in it so far.
         */
        CourseOut: {
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Description */
            description: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Book Count
             * @default 0
             */
            book_count: number;
            /**
             * Curriculum Version Count
             * @default 0
             */
            curriculum_version_count: number;
            /**
             * Question Count
             * @default 0
             */
            question_count: number;
            /** Subject */
            subject: string;
            /** Question Types */
            question_types: string[];
            /** Capabilities */
            capabilities: string[];
            /**
             * Figures Enabled
             * @default true
             */
            figures_enabled: boolean;
            /** Allowed Blueprints */
            allowed_blueprints?: string[] | null;
            /** Question Type Weights */
            question_type_weights?: {
                [key: string]: number;
            };
        };
        /**
         * CourseProgressOut
         * @description One course card on the course list: what is built, and what is next.
         */
        CourseProgressOut: {
            course: components["schemas"]["CourseOut"];
            /** Owner Email */
            owner_email: string | null;
            /** Owned By You */
            owned_by_you: boolean;
            /** Proposed Curriculum Count */
            proposed_curriculum_count: number;
            /** Approved Question Count */
            approved_question_count: number;
            /** Awaiting Review Count */
            awaiting_review_count: number;
            /** Question Set Count */
            question_set_count: number;
            /** Student Count */
            student_count: number;
            /** Coverage */
            coverage: number | null;
            /** Avg Mastery */
            avg_mastery: number | null;
            most_missed: components["schemas"]["MostMissedOut"] | null;
            /** Setup */
            setup: components["schemas"]["SetupStepOut"][];
        };
        /**
         * CourseUpdate
         * @description Omitted fields are left as they are.
         */
        CourseUpdate: {
            /** Name */
            name?: string | null;
            /** Description */
            description?: string | null;
            /** Question Types */
            question_types?: string[] | null;
            /** Subject */
            subject?: string | null;
            /** Figures Enabled */
            figures_enabled?: boolean | null;
            /** Question Type Weights */
            question_type_weights?: {
                [key: string]: number;
            } | null;
        };
        /** CoursesOverviewResponse */
        CoursesOverviewResponse: {
            /** Courses */
            courses: components["schemas"]["CourseProgressOut"][];
            /** Activity */
            activity: components["schemas"]["ActivityEventOut"][];
        };
        /**
         * CoverageCell
         * @description One (subtopic, difficulty) pair and how many questions cover it.
         */
        CoverageCell: {
            difficulty: components["schemas"]["Difficulty"];
            /** Count */
            count: number;
            state: components["schemas"]["CoverageState"];
            /**
             * Needed
             * @default 0
             */
            needed: number;
        };
        /**
         * CoverageReportResponse
         * @description The subtopic x difficulty grid, and what it means (ADR-036).
         *
         *     ``empty_cells`` and ``thin_cells`` stay separate: an empty cell is a request
         *     the adaptive engine cannot satisfy, a thin one is satisfied repetitively.
         *     ``is_servable`` is the blocking condition; ``is_ready`` is the comfortable
         *     one.
         */
        CoverageReportResponse: {
            /** Curriculum Version Id */
            curriculum_version_id: number | null;
            /** Curriculum Label */
            curriculum_label: string | null;
            /** Set Version Id */
            set_version_id: number | null;
            /** Minimum Per Cell */
            minimum_per_cell: number;
            /** Question Count */
            question_count: number;
            /** Total Cells */
            total_cells: number;
            /** Empty Cells */
            empty_cells: number;
            /** Thin Cells */
            thin_cells: number;
            /** Ready Cells */
            ready_cells: number;
            /** Gap Count */
            gap_count: number;
            /** Questions Needed */
            questions_needed: number;
            /** Is Servable */
            is_servable: boolean;
            /** Is Ready */
            is_ready: boolean;
            /** Topics */
            topics: components["schemas"]["TopicCoverage"][];
            /** Subtopics */
            subtopics: components["schemas"]["SubtopicCoverage"][];
            /** Active Run Topic Ids */
            active_run_topic_ids?: number[];
        };
        /**
         * CoverageState
         * @description What one cell of the grid means for a training run.
         * @enum {string}
         */
        CoverageState: "empty" | "thin" | "ready";
        /**
         * CoverageTargetRef
         * @description One cell a professor asked to have filled.
         */
        CoverageTargetRef: {
            /** Subtopic Id */
            subtopic_id: number;
            difficulty: components["schemas"]["Difficulty"];
        };
        /**
         * CreateCourseStyleRequest
         * @description ``POST /api/styles``: one style in the library's YAML format (CONTRIBUTING-styles.md).
         */
        CreateCourseStyleRequest: {
            /** Yaml */
            yaml: string;
        };
        /**
         * CreateCustomJudgeRequest
         * @description ``POST /api/custom-judges``. ``pattern`` is required for a ``pattern`` rule.
         */
        CreateCustomJudgeRequest: {
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Rule Text */
            rule_text: string;
            /** @default llm */
            kind: components["schemas"]["CustomJudgeKind"];
            /** Pattern */
            pattern?: string | null;
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
        };
        /**
         * CreateQuestionSetRequest
         * @description Freeze the currently approved questions under a name.
         */
        CreateQuestionSetRequest: {
            /** Label */
            label: string;
            /** Notes */
            notes?: string | null;
        };
        /** CreateQuizRequest */
        CreateQuizRequest: {
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Title */
            title: string;
            /** Description */
            description?: string | null;
            /** Questions */
            questions?: components["schemas"]["QuizQuestionIn"][];
        };
        /** CreateStudentRequest */
        CreateStudentRequest: {
            /** Display Name */
            display_name: string;
            /**
             * Email
             * Format: email
             */
            email: string;
        };
        /**
         * CurrentSetupResponse
         * @description ``GET /api/setup``: the current setup of a taxonomy, ``None`` when never set up.
         */
        CurrentSetupResponse: {
            setup: components["schemas"]["QuestionSetupOut"] | null;
        };
        /**
         * CurrentUserOut
         * @description ``/me``. A plain ``str`` email, unlike :class:`UserRead`: the seeded developer account's
         *     ``dev@local.test`` is not a deliverable address and must still be readable.
         */
        CurrentUserOut: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Email */
            email: string;
            /** Is Verified */
            is_verified: boolean;
            /**
             * Is Superuser
             * @default false
             */
            is_superuser: boolean;
        };
        /**
         * CurriculumItemLabelUpdate
         * @description A professor's edit to one topic's or subtopic's display name.
         *
         *     Only the two label fields exist here, so moving a subtopic between topics,
         *     reordering, or rewriting a stable id is not refused -- it is inexpressible.
         *     An omitted field is left alone; an empty description clears it.
         */
        CurriculumItemLabelUpdate: {
            /** Name */
            name?: string | null;
            /** Description */
            description?: string | null;
        };
        /**
         * CurriculumItemStatus
         * @description A professor's verdict on one proposed topic or subtopic.
         *
         *     Separate from :class:`CurriculumStatus`, which is the whole version's state:
         *     a professor works through a proposal item by item, so each item carries its
         *     own review status. Everything the proposer writes starts at ``PROPOSED``;
         *     nothing is ever persisted as though it had already been reviewed.
         *
         *     ``DELETED`` is not a verdict on a proposal: it is how a professor removes a topic
         *     or subtopic from a taxonomy that is already in use (ADR-050). The row stays, so
         *     that anything pointing at it still resolves, and a tree read no longer includes it.
         * @enum {string}
         */
        CurriculumItemStatus: "proposed" | "accepted" | "edited" | "rejected" | "deleted";
        /** CurriculumListResponse */
        CurriculumListResponse: {
            /** Versions */
            versions: components["schemas"]["CurriculumVersionSummary"][];
            /** Approved Version Id */
            approved_version_id: number | null;
            /** Latest Version Id */
            latest_version_id: number | null;
            /** Total */
            total: number;
        };
        /**
         * CurriculumStatus
         * @description Lifecycle of a proposed Topic -> Subtopic curriculum.
         *
         *     Only an ``APPROVED`` curriculum version may ground question generation.
         * @enum {string}
         */
        CurriculumStatus: "proposed" | "under_review" | "approved" | "superseded";
        /**
         * CurriculumVersionDeletion
         * @description What a completed delete removed, and what it cost.
         */
        CurriculumVersionDeletion: {
            /** Deleted Version Id */
            deleted_version_id: number;
            /** Deleted Topic Count */
            deleted_topic_count: number;
            /** Deleted Subtopic Count */
            deleted_subtopic_count: number;
            stranded: components["schemas"]["CurriculumVersionUsage"];
        };
        /**
         * CurriculumVersionDetail
         * @description One curriculum version with its Topic -> Subtopic hierarchy.
         */
        CurriculumVersionDetail: {
            version: components["schemas"]["CurriculumVersionSummary"];
            /** Topic Count */
            topic_count: number;
            /** Subtopic Count */
            subtopic_count: number;
            /** Topics */
            topics: components["schemas"]["TopicOut"][];
            /** Books */
            books: components["schemas"]["BookSummary"][];
            extraction_metadata: components["schemas"]["DisplayExtractionMetadata"] | null;
            /** Warnings */
            warnings: components["schemas"]["DisplayProposalWarning"][];
            usage: components["schemas"]["CurriculumVersionUsage"];
        };
        /**
         * CurriculumVersionLabelUpdate
         * @description A professor's edit to a curriculum version's label.
         *
         *     The tree is edited through ``PUT .../tree`` (ADR-050) and is never changed here,
         *     and neither is the version's status: which taxonomy the product is grounded in
         *     changes by uploading one, not by editing a row (ADR-021).
         */
        CurriculumVersionLabelUpdate: {
            /** Label */
            label: string;
        };
        /**
         * CurriculumVersionSummary
         * @description One curriculum version, without its tree.
         */
        CurriculumVersionSummary: {
            /** Id */
            id: number;
            /** Label */
            label: string;
            status: components["schemas"]["CurriculumStatus"];
            /** Generated By */
            generated_by: string | null;
            /** Source Book Ids */
            source_book_ids: number[];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Approved At */
            approved_at: string | null;
            /** Topic Count */
            topic_count: number;
            /** Subtopic Count */
            subtopic_count: number;
        };
        /**
         * CurriculumVersionUsage
         * @description What still points at a curriculum version, and how much is unrepairable.
         */
        CurriculumVersionUsage: {
            /** Question Count */
            question_count: number;
            /** Question Subtopic Link Count */
            question_subtopic_link_count: number;
            /** Question Set Count */
            question_set_count: number;
            /** Student Count */
            student_count: number;
            /** Attempt Count */
            attempt_count: number;
            /** Is Approved */
            is_approved: boolean;
        };
        /**
         * CustomJudgeKind
         * @description How a professor-written rule judge checks a question.
         *
         *     ``LLM`` asks the model one yes/no question per rule; ``PATTERN`` is a deterministic
         *     regex/AST check over the question's code, with no model call.
         * @enum {string}
         */
        CustomJudgeKind: "llm" | "pattern";
        /** CustomJudgeListResponse */
        CustomJudgeListResponse: {
            /** Judges */
            judges: components["schemas"]["CustomJudgeOut"][];
        };
        /**
         * CustomJudgeOut
         * @description One custom rule judge.
         */
        CustomJudgeOut: {
            /** Id */
            id: number;
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Rule Text */
            rule_text: string;
            kind: components["schemas"]["CustomJudgeKind"];
            /** Pattern */
            pattern: string | null;
            /** Enabled */
            enabled: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Updated At */
            updated_at: string | null;
        };
        /**
         * CustomJudgeResult
         * @description What one rule said about one question.
         */
        CustomJudgeResult: {
            /** Judge Id */
            judge_id: number;
            /** Rule Text */
            rule_text: string;
            kind: components["schemas"]["CustomJudgeKind"];
            /** Passed */
            passed: boolean | null;
            /** Reason */
            reason?: string | null;
        };
        /** DiagramFigure */
        DiagramFigure: {
            /** Alt */
            alt: string;
            /**
             * Caption
             * @default
             */
            caption: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "diagram";
            /** Source */
            source: string;
        };
        /** DiagramStimulus */
        DiagramStimulus: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "diagram";
            /** Source */
            source: string;
            /** Alt */
            alt: string;
            /**
             * Caption
             * @default
             */
            caption: string;
        };
        /**
         * Difficulty
         * @description Question difficulty. Selected from student topic mastery.
         * @enum {string}
         */
        Difficulty: "easy" | "medium" | "hard";
        /**
         * DifficultyConfusion
         * @description One pair of disagreeing difficulties, and how often it occurred.
         */
        DifficultyConfusion: {
            requested: components["schemas"]["Difficulty"];
            judged: components["schemas"]["Difficulty"];
            /** Count */
            count: number;
        };
        /**
         * DisplayExtractionMetadata
         * @description Legacy LLM proposal metadata used only to render existing rows.
         */
        DisplayExtractionMetadata: {
            /** Generated By */
            generated_by: string;
            /** Stage A Version */
            stage_a_version: string;
            /** Stage B Version */
            stage_b_version: string;
            /**
             * Books Analysed
             * @default 0
             */
            books_analysed: number;
            /**
             * Sections Analysed
             * @default 0
             */
            sections_analysed: number;
            /**
             * Sections Skipped
             * @default 0
             */
            sections_skipped: number;
            /**
             * Candidates Extracted
             * @default 0
             */
            candidates_extracted: number;
            /**
             * Groups Returned
             * @default 0
             */
            groups_returned: number;
        };
        /**
         * DisplayProposalWarning
         * @description One warning retained on a legacy LLM-generated curriculum version.
         */
        DisplayProposalWarning: {
            /** Code */
            code: string;
            /** Message */
            message: string;
            /** Location */
            location?: string | null;
        };
        /**
         * EmbeddingSwitchOut
         * @description The latest embedding model switch (Task 43); the old model serves until it is done.
         */
        EmbeddingSwitchOut: {
            /** Job Id */
            job_id: string;
            /** Model */
            model: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "done" | "failed" | "cancelled";
            /** Done */
            done: number;
            /** Total */
            total: number;
            /** Error */
            error?: string | null;
        };
        /**
         * EnumOption
         * @description One selectable enum value plus the label a UI should show for it.
         */
        EnumOption: {
            /** Value */
            value: string;
            /** Label */
            label: string;
        };
        /** ErrorModel */
        ErrorModel: {
            /** Detail */
            detail: string | {
                [key: string]: string;
            };
        };
        /**
         * EvaluationHistoryEntry
         * @description One retained evaluation of a question (ADR-030).
         *
         *     ``evaluation`` is the stored blob rather than a parsed
         *     :class:`PedagogicalEvaluation`, because history includes rows written under
         *     an older rubric that may no longer validate. Dropping them would be losing
         *     the record this table exists to keep, so the summary columns beside it are
         *     what a client should read first.
         */
        EvaluationHistoryEntry: {
            /** Id */
            id: number;
            /** Question Id */
            question_id: number;
            /** Run Id */
            run_id: string;
            trigger: components["schemas"]["EvaluationTrigger"];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Judge Model */
            judge_model: string | null;
            /** Rubric Version */
            rubric_version: string | null;
            /** Eval Status */
            eval_status: string | null;
            /** Gate */
            gate: string | null;
            /** Passed Metrics */
            passed_metrics: number | null;
            /** Is Current */
            is_current: boolean;
            /** Evaluation */
            evaluation: {
                [key: string]: unknown;
            } | null;
        };
        /**
         * EvaluationHistoryResponse
         * @description A question's judge history, newest first.
         */
        EvaluationHistoryResponse: {
            /** Question Id */
            question_id: number;
            /** Evaluations */
            evaluations: components["schemas"]["EvaluationHistoryEntry"][];
            /** Total */
            total: number;
        };
        /**
         * EvaluationTrigger
         * @description What caused a pedagogical evaluation to be recorded.
         *
         *     Every stored evaluation names its cause, so a bulk re-run's output stays
         *     distinguishable from the evaluation a question received when it was first
         *     generated (ADR-030).
         * @enum {string}
         */
        EvaluationTrigger: "generation" | "batch_rerun" | "professor_edit";
        /**
         * ExampleOption
         * @description One choice of a choice-type example.
         */
        ExampleOption: {
            /** Text */
            text: string;
            /**
             * Correct
             * @default false
             */
            correct: boolean;
        };
        /**
         * ExampleQuestion
         * @description One worked example shown on a style card, answer key included.
         *
         *     Mirrors ``ExampleQuestion`` in ``frontend/src/app/experiments/question-setup/mock-types.ts``.
         */
        ExampleQuestion: {
            /** Prompt */
            prompt: string;
            /** Code */
            code?: string | null;
            /** Options */
            options?: components["schemas"]["ExampleOption"][];
            /** Lines */
            lines?: string[];
            /** Answer */
            answer?: string | null;
            /** Tests */
            tests?: number | null;
            /** Solution */
            solution?: string | null;
            /** Test Cases */
            test_cases?: components["schemas"]["ExampleTestCase"][];
            /** Answer Fields */
            answer_fields?: {
                [key: string]: unknown;
            };
            /** Stimulus */
            stimulus?: (components["schemas"]["CodeStimulus"] | components["schemas"]["DiagramStimulus"] | components["schemas"]["ChartStimulus"] | components["schemas"]["TableStimulus"] | components["schemas"]["SvgStimulus"]) | null;
            /**
             * Explanation
             * @default
             */
            explanation: string;
            /**
             * Grounding
             * @default
             */
            grounding: string;
            /** Figure */
            figure?: (components["schemas"]["DiagramFigure"] | components["schemas"]["ChartFigure"] | components["schemas"]["ComputedFigure"]) | null;
        };
        /**
         * ExampleTestCase
         * @description One hidden test of a code example. Same shape as a generated question's test case
         *     (``app.generation.schemas.ExecutableTestCase``), which this pure module cannot import.
         */
        ExampleTestCase: {
            /**
             * Stdin
             * @default
             */
            stdin: string;
            /** Stdout */
            stdout?: string | null;
            /** Assert */
            assert?: string | null;
        };
        /** ExperimentalRecipeDraftOut */
        ExperimentalRecipeDraftOut: {
            /** Yaml */
            yaml: string;
            /** Problems */
            problems: string[];
            recipe: components["schemas"]["TutorialRecipe"] | null;
        };
        /**
         * ExperimentalRecipeDraftRequest
         * @description What the professor asks for; with ``current_yaml``, a revision of that recipe.
         */
        ExperimentalRecipeDraftRequest: {
            /** Description */
            description: string;
            /** Current Yaml */
            current_yaml?: string | null;
        };
        /**
         * ExperimentalRecipeExample
         * @description A block shown while making the recipe (``POST /try``), sent back to keep on save.
         */
        ExperimentalRecipeExample: {
            /** Subtopic Id */
            subtopic_id: number;
            guidance_level: components["schemas"]["GuidanceLevel"];
            /** Payload */
            payload: {
                [key: string]: unknown;
            };
            /** Chunk Ids */
            chunk_ids: string[];
            /**
             * Model
             * @default
             */
            model: string;
        };
        /**
         * ExperimentalRecipeOut
         * @description A recipe from the experimental recipe builder: its YAML and the fields a list shows.
         */
        ExperimentalRecipeOut: {
            /** Id */
            id: number;
            /** Recipe Id */
            recipe_id: string;
            /** Name */
            name: string;
            /** Summary */
            summary: string;
            renderer: components["schemas"]["TutorialRenderer"];
            /** Yaml */
            yaml: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            recipe: components["schemas"]["TutorialRecipe"];
            /**
             * Blocks Retired
             * @default 0
             */
            blocks_retired: number;
            /**
             * Examples Kept
             * @default 0
             */
            examples_kept: number;
        };
        /**
         * ExperimentalRecipeTryOut
         * @description One block written from the recipe, never saved. ``error`` when it stayed invalid.
         */
        ExperimentalRecipeTryOut: {
            renderer: components["schemas"]["TutorialRenderer"];
            guidance_level: components["schemas"]["GuidanceLevel"];
            /** Payload */
            payload: {
                [key: string]: unknown;
            };
            /** Chunk Ids */
            chunk_ids: string[];
            /** Error */
            error: string | null;
            /** Model */
            model: string;
        };
        /** ExperimentalRecipeTryRequest */
        ExperimentalRecipeTryRequest: {
            /** Yaml */
            yaml: string;
            /** Subtopic Id */
            subtopic_id: number;
            guidance_level: components["schemas"]["GuidanceLevel"];
        };
        /** ExperimentalRecipeYaml */
        ExperimentalRecipeYaml: {
            /** Yaml */
            yaml: string;
            /** Examples */
            examples?: components["schemas"]["ExperimentalRecipeExample"][];
        };
        /**
         * ExtractionWarning
         * @description One thing that went wrong, or could not be determined, during extraction.
         *
         *     Warnings are surfaced to the professor rather than logged and forgotten: an
         *     extraction that quietly dropped half a book is worse than one that says so.
         */
        ExtractionWarning: {
            code: components["schemas"]["ExtractionWarningCode"];
            /** Message */
            message: string;
            /** Location */
            location?: string | null;
            /** @default defect */
            severity: components["schemas"]["WarningSeverity"];
        };
        /**
         * ExtractionWarningCode
         * @description Machine-readable caveats a book document may declare about itself.
         *
         *     A closed vocabulary so the UI can group and explain them; ``OTHER`` is the
         *     escape hatch for a producer-specific caveat, whose detail lives in the
         *     warning's message.
         * @enum {string}
         */
        ExtractionWarningCode: "no_page_numbers" | "producer_inferred_structure" | "missing_heading" | "source_text_unreadable" | "section_text_truncated" | "metadata_unavailable" | "other";
        /**
         * FailedRunTarget
         * @description A gap target whose generation call reached the provider and failed.
         *
         *     The chunk was retrieved and the request was well formed; the model call
         *     itself did not return a usable question. What the run already produced is
         *     kept (ADR-032), so this is reported beside ``generated`` rather than raised.
         */
        FailedRunTarget: {
            /** Subtopic Id */
            subtopic_id: number;
            difficulty: components["schemas"]["Difficulty"];
            /** Chunk Id */
            chunk_id: string;
            /** Error */
            error: string;
        };
        /**
         * FieldLimitOut
         * @description One field of the taxonomy contract, and the bounds the validator enforces.
         *
         *     Published structurally as well as inside the prompt, so a form can bind its
         *     input limits to the contract rather than hard-coding them.
         */
        FieldLimitOut: {
            /** Path */
            path: string;
            /** Required */
            required: boolean;
            /** Kind */
            kind: string;
            /** Min Length */
            min_length: number | null;
            /** Max Length */
            max_length: number | null;
            /** Meaning */
            meaning: string;
        };
        /**
         * FigureCopyOut
         * @description One copy of a computed-figure question, made by its program for one seed (ADR-080).
         */
        FigureCopyOut: {
            /** Ordinal */
            ordinal: number;
            /** Seed */
            seed: number;
            /** Prompt */
            prompt: string;
            /** Reference Solution */
            reference_solution: string | null;
            /** Content */
            content: {
                [key: string]: unknown;
            };
        };
        /**
         * GapsRunTarget
         * @description One multiple-choice question per coverage gap (``POST /coverage/generation-runs``).
         */
        GapsRunTarget: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "gaps";
            /** Targets */
            targets: components["schemas"]["CoverageTargetRef"][];
        };
        /**
         * GenerateBatchResponse
         * @description What a per-chunk run produced, and what it had planned to produce.
         *
         *     ``created`` may be short of ``planned`` when the provider failed part-way: each
         *     question commits on its own, so a partial batch is a real outcome (ADR-032).
         */
        GenerateBatchResponse: {
            /** Created */
            created: number;
            /** Question Ids */
            question_ids: number[];
            /** Questions */
            questions: components["schemas"]["QuestionSummary"][];
            /** Planned */
            planned: components["schemas"]["PlannedQuestionOut"][];
        };
        /**
         * GenerateTutorialBlockRequest
         * @description ``POST /api/tutorial-blocks``: generate one block of a recipe for a subtopic.
         */
        GenerateTutorialBlockRequest: {
            /** Subtopic Id */
            subtopic_id: number;
            /** Recipe Id */
            recipe_id: string;
            guidance_level: components["schemas"]["GuidanceLevel"];
            /** Code */
            code?: string | null;
        };
        /**
         * GeneratedRunQuestion
         * @description One question a generation run produced, and how its aim landed.
         *
         *     ``requested_subtopic_id`` is the gap the professor picked; ``claimed_*`` is
         *     what the generator classified the question as after reading the chunk
         *     (ADR-031). ``aim_matched`` is the two agreeing at the topic level -- reported,
         *     never used to filter, so a drift is visible in the review queue instead.
         */
        GeneratedRunQuestion: {
            /** Question Id */
            question_id: number;
            /** Requested Subtopic Id */
            requested_subtopic_id: number;
            requested_difficulty: components["schemas"]["Difficulty"];
            /** Claimed Topic Id */
            claimed_topic_id: number | null;
            /** Claimed Subtopic Ids */
            claimed_subtopic_ids: number[];
            /** Chunk Id */
            chunk_id: string;
            status: components["schemas"]["QuestionStatus"];
            /** Aim Matched */
            aim_matched: boolean;
        };
        /**
         * GenerationAttempt
         * @description One model call that tried to produce this question (ADR-032).
         *
         *     A question that took three attempts is one question with three attempts, not
         *     three questions: separate rows would fill the bank with drafts that every
         *     later query would have to learn to exclude, and the adaptive engine has no
         *     use for a draft that was never valid.
         *
         *     The claim is recorded as the model made it, duplicates and non-existent ids
         *     included, because it is the evidence for how this generator fails. What
         *     actually reached the columns is narrower -- see
         *     :class:`~app.generation.spec.TaxonomyClaimOutcome`.
         */
        GenerationAttempt: {
            /** Number */
            number: number;
            /** Claimed Topic Id */
            claimed_topic_id?: number | null;
            /** Claimed Subtopic Ids */
            claimed_subtopic_ids?: number[];
            /** Violations */
            violations?: components["schemas"]["ClaimViolation"][];
            /** Detail */
            detail?: string | null;
            /** Failed Checks */
            failed_checks?: components["schemas"]["QuestionCheck"][];
            /**
             * Malformed
             * @default false
             */
            malformed: boolean;
            /** Accepted */
            accepted: boolean;
            /** Model */
            model?: string | null;
        };
        /**
         * GenerationRoundOut
         * @description ``GET /api/rounds/{id}``: one round's status and progress.
         */
        GenerationRoundOut: {
            /** Id */
            id: number;
            /** Setup Id */
            setup_id: number;
            /** Number */
            number: number;
            status: components["schemas"]["RoundStatus"];
            /** Requested */
            requested: number;
            /** Produced */
            produced: number;
            /** Dropped */
            dropped: number;
            /**
             * Skipped
             * @default 0
             */
            skipped: number;
            /** Skip Reason */
            skip_reason?: string | null;
            /**
             * Lessons Applied
             * @default 0
             */
            lessons_applied: number;
            /** Lessons Error */
            lessons_error?: string | null;
            /** Drift Warning */
            drift_warning?: string | null;
            /** First Attempt Passed */
            first_attempt_passed?: number | null;
            /** Saturated */
            saturated?: string | null;
            /** Error */
            error: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Started At */
            started_at: string | null;
            /** Finished At */
            finished_at: string | null;
        };
        /**
         * GenerationRunPlan
         * @description ``200`` for ``dry_run``: the planned questions and their cost. Nothing was run.
         */
        GenerationRunPlan: {
            /** Kind */
            kind: string;
            /** Planned */
            planned: components["schemas"]["PlannedRunQuestion"][];
            totals: components["schemas"]["GenerationRunTotals"];
        };
        /**
         * GenerationRunRequest
         * @description ``POST /api/generation-runs``: one target kind per run (ADR-066).
         */
        GenerationRunRequest: {
            /** Target */
            target: components["schemas"]["ChunksRunTarget"] | components["schemas"]["GapsRunTarget"] | components["schemas"]["SetupCellsRunTarget"] | components["schemas"]["RegenerateRunTarget"];
            /**
             * Dry Run
             * @default false
             */
            dry_run: boolean;
        };
        /**
         * GenerationRunResponse
         * @description The outcome of one coverage "Generate" run.
         *
         *     Always 200, even when ``failed`` is non-empty: a run that produced some
         *     questions and lost others part-way is a real, reportable outcome, not an
         *     error to swallow the successes for.
         */
        GenerationRunResponse: {
            /** Run Id */
            run_id: string;
            /** Generated */
            generated: components["schemas"]["GeneratedRunQuestion"][];
            /** Skipped */
            skipped: components["schemas"]["SkippedRunTarget"][];
            /** Failed */
            failed: components["schemas"]["FailedRunTarget"][];
            /** Possible Duplicates */
            possible_duplicates: number;
        };
        /**
         * GenerationRunStarted
         * @description ``202``: the run is queued. Follow ``job_id`` in ``GET /api/jobs``.
         */
        GenerationRunStarted: {
            /** Kind */
            kind: string;
            /** Job Id */
            job_id: string;
            /** Round Id */
            round_id?: number | null;
        };
        /**
         * GenerationRunTotals
         * @description What a run costs on the first attempt of every question.
         *
         *     A question that fails a check is retried, up to ``max_attempts_per_question`` times, so
         *     the real count can be higher. ``judge_calls`` is ``None`` for a round: its judges are
         *     the setup's enabled judges and rules, run inside the retry loop.
         */
        GenerationRunTotals: {
            /** Questions To Create */
            questions_to_create: number;
            /** Generation Calls */
            generation_calls: number;
            /** Judge Calls */
            judge_calls: number | null;
            /** Max Attempts Per Question */
            max_attempts_per_question: number;
            /**
             * Identical Repeats
             * @default 0
             */
            identical_repeats: number;
        };
        /**
         * GeneratorKind
         * @description Which generator produced a question.
         *
         *     Base and personalized generators must stay distinguishable so their output
         *     quality can be compared over time.
         * @enum {string}
         */
        GeneratorKind: "base" | "personalized";
        /**
         * GuidanceLevel
         * @description How much a tutorial block does for the student, from most to least (BKT-driven).
         * @enum {string}
         */
        GuidanceLevel: "worked" | "faded" | "cue";
        /**
         * GuidelineListResponse
         * @description ``GET /api/guidelines``: the course subject's pending and active guidelines.
         */
        GuidelineListResponse: {
            /** Active Support */
            active_support: number;
            /** Guidelines */
            guidelines: components["schemas"]["GuidelineOut"][];
        };
        /**
         * GuidelineOut
         * @description One learned guideline (ADR-063): pending until two reviews or a confirm, then sent.
         */
        GuidelineOut: {
            /** Id */
            id: number;
            /** Target */
            target: string;
            question_type: components["schemas"]["QuestionType"] | null;
            /** Text */
            text: string;
            status: components["schemas"]["GuidelineStatus"];
            /** Support Count */
            support_count: number;
            /** Review Ids */
            review_ids: number[];
            /** Confirmed By Professor */
            confirmed_by_professor: boolean;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Updated At */
            updated_at: string | null;
        };
        /**
         * GuidelineStatus
         * @description Where a learned guideline stands (ADR-063 point 4).
         *
         *     Only ``ACTIVE`` ones are sent: at least two distinct supporting reviews, or the
         *     professor's confirmation. ``PENDING`` waits for that. ``RETIRED`` was dropped, merged,
         *     or deleted by the professor; ``REFUSED`` was an output-contract rule the deterministic
         *     filter would not store as a preference. Both are kept for the record, never sent.
         * @enum {string}
         */
        GuidelineStatus: "pending" | "active" | "retired" | "refused";
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /**
         * HealthResponse
         * @description Liveness, including a real database round-trip.
         */
        HealthResponse: {
            /** Status */
            status: string;
            /** Version */
            version: string;
            /** Environment */
            environment: string;
            /** Database Ok */
            database_ok: boolean;
            /** Llm Configured */
            llm_configured: boolean;
            /** Llm Status */
            llm_status: string;
        };
        /**
         * InstructionStamp
         * @description Which type instruction produced a question (ADR-040).
         *
         *     ``generator_label`` names the code path and is always ``base@1``; this names
         *     the text. Two questions with the same label and different fingerprints were
         *     written from different instructions.
         */
        InstructionStamp: {
            /**
             * Source
             * @enum {string}
             */
            source: "learned" | "shipped";
            /** Fingerprint */
            fingerprint: string;
            /** Rule Count */
            rule_count: number;
            /** Review Count */
            review_count: number;
        };
        /** JobListResponse */
        JobListResponse: {
            /** Jobs */
            jobs: components["schemas"]["JobOut"][];
        };
        /**
         * JobOut
         * @description One entry of the Jobs panel, whichever table the job lives in.
         *
         *     ``id`` is ``job-<n>`` (bulk generation, coverage fill), ``round-<n>`` (question round) or
         *     ``judge-<run id>`` (judge re-run). ``link`` is a course-relative page holding the job's
         *     output. ``counts`` names the numbers worth showing for this kind, e.g. ``dropped``.
         *     ``result`` is what the old blocking response returned, for the kinds that had one:
         *     :class:`GenerateBatchResponse` for bulk generation, :class:`GenerationRunResponse` for a
         *     coverage fill, :class:`BookImportResult` for a book import,
         *     :class:`RegenerateQuestionResponse` for a regeneration.
         */
        JobOut: {
            /** Id */
            id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "bulk_generation" | "coverage_fill" | "book_import" | "embedding_switch" | "source_embedding" | "regeneration" | "tutorial_pregeneration" | "question_round" | "judge_run";
            /** Title */
            title: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "done" | "failed" | "cancelled";
            /** Done */
            done: number;
            /** Total */
            total: number;
            /** Counts */
            counts?: {
                [key: string]: number;
            };
            /** Error */
            error?: string | null;
            /** Link */
            link?: string | null;
            /** Result */
            result?: components["schemas"]["GenerateBatchResponse"] | components["schemas"]["GenerationRunResponse"] | components["schemas"]["BookImportResult"] | components["schemas"]["RegenerateQuestionResponse"] | null;
            /**
             * Can Cancel
             * @default false
             */
            can_cancel: boolean;
            /**
             * Cancel Requested
             * @default false
             */
            cancel_requested: boolean;
            /** Retry Label */
            retry_label?: string | null;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Started At */
            started_at?: string | null;
            /** Finished At */
            finished_at?: string | null;
        };
        /**
         * JobStartedResponse
         * @description ``202`` from a route that queued a background job; follow it in ``GET /api/jobs``.
         */
        JobStartedResponse: {
            /** Job Id */
            job_id: string;
        };
        /**
         * JudgeBatchRunOut
         * @description One bulk re-run, as a professor needs to see it.
         *
         *     ``provider_batch_ids`` is a list because a bank larger than the per-job cap
         *     is split into several provider jobs that share this one run id.
         */
        JudgeBatchRunOut: {
            /** Run Id */
            run_id: string;
            status: components["schemas"]["JudgeBatchStatus"];
            /** Model */
            model: string;
            /** Rubric Version */
            rubric_version: string;
            /** Provider Batch Ids */
            provider_batch_ids: string[];
            /** Question Count */
            question_count: number;
            /** Completed Count */
            completed_count: number;
            /** Failed Count */
            failed_count: number;
            /** Submitted At */
            submitted_at: string | null;
            /** Completed At */
            completed_at: string | null;
            /** Error Detail */
            error_detail: string | null;
        };
        /**
         * JudgeBatchStatus
         * @description Lifecycle of one bulk judge re-run.
         *
         *     The provider reports a finer sequence (``validating``, ``finalizing``);
         *     those map onto ``IN_PROGRESS`` because they mean the same thing to a
         *     professor waiting for results. ``CANCELLED`` at the provider is recorded as
         *     ``FAILED`` with the cancellation named in ``error_detail``.
         * @enum {string}
         */
        JudgeBatchStatus: "submitted" | "in_progress" | "completed" | "failed" | "expired";
        /**
         * JudgeGate
         * @description The judge's overall suggestion, derived from how many metrics passed.
         *
         *     Advisory only. The professor's own :class:`ReviewDecision` is the authority;
         *     this is what the professor sees beside the question while deciding.
         * @enum {string}
         */
        JudgeGate: "approved" | "needs_review" | "reject";
        /**
         * JudgeMetricId
         * @description The four things the advisory judge is asked, one model call each.
         *
         *     Separate calls rather than one rubric: a single reviewer asked for four
         *     unrelated judgements at once lets a strong opinion on one bleed into the
         *     others, and a malformed answer costs all four.
         * @enum {string}
         */
        JudgeMetricId: "issues" | "subtopic" | "difficulty" | "generatability";
        /** JudgePromptListResponse */
        JudgePromptListResponse: {
            /** Prompts */
            prompts: components["schemas"]["JudgePromptOut"][];
            /** Rubric Version */
            rubric_version: string;
            /** Shipped Rubric Version */
            shipped_rubric_version: string;
        };
        /**
         * JudgePromptOut
         * @description One metric judge's system prompt, shipped or professor-edited (ADR-038).
         */
        JudgePromptOut: {
            metric: components["schemas"]["JudgeMetricId"];
            /** Label */
            label: string;
            /** System Prompt */
            system_prompt: string;
            /** Shipped Prompt */
            shipped_prompt: string;
            /** Edited */
            edited: boolean;
            /** Learned */
            learned: boolean;
            /** Rules */
            rules: string[];
            /** Evidence Count */
            evidence_count: number;
            /** Available Disagreements */
            available_disagreements: number;
            /** Revision */
            revision: number;
            /** Note */
            note: string | null;
            /** Updated At */
            updated_at: string | null;
        };
        /**
         * JudgePromptRefreshResponse
         * @description What one learned judge repair did (ADR-039).
         */
        JudgePromptRefreshResponse: {
            prompt: components["schemas"]["JudgePromptOut"];
            /** Rubric Version */
            rubric_version: string;
            /** Rubric Version Changed */
            rubric_version_changed: boolean;
            /** Learned */
            learned: boolean;
            /** Rule Count */
            rule_count: number;
            /** Evidence Count */
            evidence_count: number;
        };
        /**
         * JudgePromptRequest
         * @description A professor's replacement text for one judge.
         */
        JudgePromptRequest: {
            /** System Prompt */
            system_prompt: string;
            /** Note */
            note?: string | null;
        };
        /** JudgePromptSaveResponse */
        JudgePromptSaveResponse: {
            prompt: components["schemas"]["JudgePromptOut"];
            /** Rubric Version */
            rubric_version: string;
            /** Rubric Version Changed */
            rubric_version_changed: boolean;
        };
        /**
         * JudgeRerunPreviewOut
         * @description What "Run judges" would do for the course right now.
         */
        JudgeRerunPreviewOut: {
            /** Enabled */
            enabled: boolean;
            /** Disabled Reason */
            disabled_reason?: string | null;
            /** Eligible */
            eligible: number;
            /** Active Run Id */
            active_run_id?: string | null;
        };
        /**
         * JudgeScorecardOut
         * @description One judge on ``GET /api/judges/scorecard`` (ADR-064, m8).
         */
        JudgeScorecardOut: {
            metric: components["schemas"]["JudgeMetricId"];
            /** N */
            n: number;
            /** Agreements */
            agreements: number;
            /** Agreement */
            agreement: number | null;
            /** Kappa */
            kappa: number | null;
            /** Agreement Low */
            agreement_low: number | null;
            /** Agreement High */
            agreement_high: number | null;
            /** Missed */
            missed: number;
            /** False Alarms */
            false_alarms: number;
            /** Flags */
            flags: number;
            /** Flag Rate */
            flag_rate: number | null;
            /** Retries */
            retries: number;
            /** Drops */
            drops: number;
        };
        /**
         * JudgeScorecardResponse
         * @description Per-judge agreement, κ, Wilson 95% range, and round retries/drops.
         */
        JudgeScorecardResponse: {
            /** Judges */
            judges: components["schemas"]["JudgeScorecardOut"][];
        };
        /**
         * JudgeStatsOut
         * @description Step 13: how often the professor agreed with one judge, pooled over styles' windows.
         */
        JudgeStatsOut: {
            metric: components["schemas"]["JudgeMetricId"];
            /** Observations */
            observations: number;
            /** Agreements */
            agreements: number;
            /** Agreement Rate */
            agreement_rate: number | null;
        };
        /** JudgeStatsResponse */
        JudgeStatsResponse: {
            /** Rubric Version */
            rubric_version: string;
            /** Judges */
            judges: components["schemas"]["JudgeStatsOut"][];
            /** Styles */
            styles: components["schemas"]["StyleTrustOut"][];
            /** Held Out Pairs */
            held_out_pairs: number;
            /** Held Out Needed */
            held_out_needed: number;
            /** Learning Enabled */
            learning_enabled: boolean;
            /** Learning Paused */
            learning_paused: boolean;
            /** Trusted Style Count */
            trusted_style_count: number;
            /** Min Observations */
            min_observations: number;
            /** Min Agreement */
            min_agreement: number;
            /** Min Acceptance */
            min_acceptance: number;
            /** Min Topic Local */
            min_topic_local: number;
        };
        /**
         * LLMProvider
         * @description Supported LLM providers (ADR-068; their endpoints and defaults: ``app.llm_providers``).
         *
         *     ``NONE`` keeps the UI runnable without credentials (ADR-010). Every other provider is
         *     called through the same OpenAI-compatible client; ``CUSTOM`` is any such endpoint.
         * @enum {string}
         */
        LLMProvider: "openrouter" | "azure" | "openai" | "anthropic" | "xai" | "deepseek" | "custom" | "none";
        /**
         * MasteryBand
         * @description Coarse band derived from a BKT mastery probability.
         * @enum {string}
         */
        MasteryBand: "low" | "medium" | "high";
        /**
         * MetricAgreement
         * @description How often one judge's answer matched the professor's on the same point.
         */
        MetricAgreement: {
            metric: components["schemas"]["JudgeMetricId"];
            /** N */
            n: number;
            /** Agreement */
            agreement: number | null;
            /** Missed */
            missed: number;
            /** False Alarms */
            false_alarms: number;
        };
        /**
         * MetricFaultsOut
         * @description How often one judge was at fault within one panel (ADR-041).
         */
        MetricFaultsOut: {
            metric: components["schemas"]["JudgeMetricId"];
            /** Label */
            label: string;
            /** Missed */
            missed: number;
            /** False Alarms */
            false_alarms: number;
            /** Faults */
            faults: number;
            /** Fault Rate */
            fault_rate: number | null;
        };
        /**
         * MetricResult
         * @description One judge's answer, reduced to a pass flag plus what it actually said.
         *
         *     ``passed`` is derived, never reported by the judge: three of the four judges
         *     return a value rather than a verdict, and whether that value counts as a pass
         *     is decided here by comparing it with what the generator claimed. A judge
         *     asked to grade itself would be answering a different question.
         */
        MetricResult: {
            metric: components["schemas"]["JudgeMetricId"];
            /** @default completed */
            status: components["schemas"]["MetricStatus"];
            /** Passed */
            passed?: boolean | null;
            /** Rationale */
            rationale?: string | null;
            /** Error Detail */
            error_detail?: string | null;
            /** Issue Codes */
            issue_codes?: components["schemas"]["RejectionReason"][];
            /** Custom Issue */
            custom_issue?: string | null;
            /** Proposed Topic Id */
            proposed_topic_id?: number | null;
            /** Proposed Subtopic Ids */
            proposed_subtopic_ids?: number[];
            proposed_difficulty?: components["schemas"]["Difficulty"] | null;
        };
        /**
         * MetricStatus
         * @description Whether one judge answered.
         * @enum {string}
         */
        MetricStatus: "completed" | "error";
        /** MetricTrust */
        MetricTrust: {
            /** Observations */
            observations: number;
            /** Agreements */
            agreements: number;
            /** Agreement Rate */
            agreement_rate: number;
            /** Trusted */
            trusted: boolean;
            /**
             * Audit Revoked
             * @default false
             */
            audit_revoked: boolean;
            /** Local Observations */
            local_observations?: number | null;
        };
        /** MetricTrustOut */
        MetricTrustOut: {
            /** Observations */
            observations: number;
            /** Agreements */
            agreements: number;
            /** Agreement Rate */
            agreement_rate: number;
            /** Trusted */
            trusted: boolean;
            /** Audit Revoked */
            audit_revoked: boolean;
            /** Local Observations */
            local_observations?: number | null;
        };
        /**
         * ModelRole
         * @description What a model is used for; each can be pointed at its own provider and model.
         * @enum {string}
         */
        ModelRole: "generation" | "judges" | "agent" | "tutorials" | "ask_why" | "embeddings" | "transcription";
        /** ModelSettingsResponse */
        ModelSettingsResponse: {
            /** Roles */
            roles: components["schemas"]["RoleSettingsResponse"][];
            /** Providers */
            providers: components["schemas"]["ProviderOut"][];
            /** Can Edit */
            can_edit: boolean;
            /**
             * Route
             * @enum {string}
             */
            route: "openrouter" | "azure" | "openai" | "anthropic" | "xai" | "deepseek" | "custom";
            /**
             * Route Source
             * @enum {string}
             */
            route_source: "db" | "env";
        };
        /** MostMissedOut */
        MostMissedOut: {
            /** Subtopic */
            subtopic: string;
            /** Topic */
            topic: string;
            /** Miss Rate */
            miss_rate: number;
            /** Attempts */
            attempts: number;
        };
        /**
         * ParsonsBlockOut
         * @description One draggable block, including the indentation it should display with.
         */
        ParsonsBlockOut: {
            /** Id */
            id: string;
            /** Text */
            text: string;
            /** Indent */
            indent: number;
        };
        /**
         * PedagogicalEvalStatus
         * @description Whether the judges ran at all, and how completely.
         * @enum {string}
         */
        PedagogicalEvalStatus: "completed" | "partial" | "skipped" | "error";
        /**
         * PedagogicalEvaluation
         * @description Every judge answer for one question, plus the gate derived from them.
         */
        PedagogicalEvaluation: {
            /** Question Id */
            question_id?: number | null;
            status: components["schemas"]["PedagogicalEvalStatus"];
            /** Skip Reason */
            skip_reason?: string | null;
            gate?: components["schemas"]["JudgeGate"] | null;
            /** Metrics */
            metrics?: components["schemas"]["MetricResult"][];
            /** Judge Model */
            judge_model?: string | null;
            /**
             * Rubric Version
             * @default question-metrics@3
             */
            rubric_version: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at?: string;
        };
        /**
         * PersonalizationEvidence
         * @description Which preferences and reviews shaped a personalized question (ADR-025).
         */
        PersonalizationEvidence: {
            /** Preference Ids */
            preference_ids: number[];
            /** Review Ids */
            review_ids: number[];
            /** Profile Version */
            profile_version?: string | null;
        };
        /**
         * PlannedQuestionOut
         * @description One question a compiled run will ask for, in the order it will be asked.
         */
        PlannedQuestionOut: {
            /** Chunk Id */
            chunk_id: string;
            difficulty: components["schemas"]["Difficulty"];
            question_type: components["schemas"]["QuestionType"];
        };
        /**
         * PlannedRunQuestion
         * @description One question a run would ask for. Which fields are set depends on the kind.
         */
        PlannedRunQuestion: {
            difficulty?: components["schemas"]["Difficulty"] | null;
            question_type?: components["schemas"]["QuestionType"] | null;
            /** Chunk Id */
            chunk_id?: string | null;
            /** Subtopic Id */
            subtopic_id?: number | null;
            /** Style Id */
            style_id?: string | null;
            /** Question Id */
            question_id?: number | null;
        };
        /** PlannedTutorialBlock */
        PlannedTutorialBlock: {
            /** Subtopic Id */
            subtopic_id: number;
            /** Recipe Id */
            recipe_id: string;
            guidance_level: components["schemas"]["GuidanceLevel"];
        };
        /**
         * PollBatchRunResponse
         * @description What one poll collected.
         *
         *     ``already_recorded`` is published so that re-polling a finished run reads as
         *     "nothing new" rather than as a run that produced nothing.
         */
        PollBatchRunResponse: {
            run: components["schemas"]["JudgeBatchRunOut"];
            status: components["schemas"]["JudgeBatchStatus"];
            /** Ingested */
            ingested: number;
            /** Failed */
            failed: number;
            /** Already Recorded */
            already_recorded: number;
        };
        /**
         * PossibleDuplicateOut
         * @description One existing question a freshly generated one scored as a likely
         *     duplicate of (coverage Generate m3). A soft flag, never a gate.
         */
        PossibleDuplicateOut: {
            /** Question Id */
            question_id: number;
            /** Prompt Excerpt */
            prompt_excerpt: string;
            /** Score */
            score: number;
        };
        /** ProviderModel */
        ProviderModel: {
            /** Id */
            id: string;
            /** Name */
            name: string;
            /** Context Length */
            context_length?: number | null;
            /** Prompt Price */
            prompt_price?: number | null;
            /** Completion Price */
            completion_price?: number | null;
        };
        /**
         * ProviderOut
         * @description One provider as the app calls it (ADR-068). The key is only ever masked.
         */
        ProviderOut: {
            /**
             * Id
             * @enum {string}
             */
            id: "openrouter" | "azure" | "openai" | "anthropic" | "xai" | "deepseek" | "custom";
            /** Label */
            label: string;
            /** Base Url */
            base_url: string | null;
            /** Base Url Required */
            base_url_required: boolean;
            /** Api Key Masked */
            api_key_masked: string | null;
            /** Chat Model */
            chat_model: string | null;
            /** Embedding Model */
            embedding_model: string | null;
            /** Embeds */
            embeds: boolean;
            /** Lists Models */
            lists_models: boolean;
            /** Configured */
            configured: boolean;
            /** Saved */
            saved: ("base_url" | "api_key" | "chat_model")[];
        };
        /**
         * ProviderUpdate
         * @description A provider's values to test and save. Empty or ``null`` keeps what is there.
         */
        ProviderUpdate: {
            /** Base Url */
            base_url?: string | null;
            /** Api Key */
            api_key?: string | null;
            /** Chat Model */
            chat_model?: string | null;
        };
        /**
         * QuadrantCell
         * @description Which of the four judge/professor outcomes a reviewed question fell into.
         *
         *     The two agreeing cells are not interchangeable and neither are the two
         *     disagreeing ones (ADR-034). Only :attr:`MISSED` makes auto-acceptance unsafe:
         *     it is the sole cell where the judge vouched for a question the professor
         *     would not have kept.
         * @enum {string}
         */
        QuadrantCell: "confirmed_good" | "missed" | "false_alarm" | "confirmed_bad";
        /**
         * QuadrantCounts
         * @description How many pairs fell into each of the four outcomes (ADR-034).
         *
         *     ``auto_accept_precision`` is ``confirmed_good / (confirmed_good + missed)``:
         *     the two cells where the judge did *not* accept are absent from it, because
         *     auto-acceptance would never have released those questions. Publishing all
         *     four makes that visible, so a professor can see which cell to work on rather
         *     than inferring it from a rate.
         */
        QuadrantCounts: {
            /**
             * Confirmed Good
             * @default 0
             */
            confirmed_good: number;
            /**
             * Missed
             * @default 0
             */
            missed: number;
            /**
             * False Alarm
             * @default 0
             */
            false_alarm: number;
            /**
             * Confirmed Bad
             * @default 0
             */
            confirmed_bad: number;
        };
        /**
         * QuestionCheck
         * @description One deterministic or LLM check performed on a question.
         */
        QuestionCheck: {
            /** Name */
            name: string;
            /** Passed */
            passed: boolean;
            /**
             * Deterministic
             * @default true
             */
            deterministic: boolean;
            /**
             * Severity
             * @default error
             * @constant
             */
            severity: "error";
            /** Detail */
            detail?: string | null;
            /** Evidence */
            evidence?: string | null;
        };
        /**
         * QuestionDetail
         * @description One question with everything the review screen needs.
         */
        QuestionDetail: {
            question: components["schemas"]["QuestionSummary"];
            /** Reference Solution */
            reference_solution: string | null;
            /** Tests */
            tests: string | null;
            /** Spec */
            spec: {
                [key: string]: unknown;
            } | null;
            /** Content */
            content: {
                [key: string]: unknown;
            } | null;
            /** Sources */
            sources: {
                [key: string]: unknown;
            }[];
            taxonomy: components["schemas"]["QuestionTaxonomy"];
            /** Validation Passed */
            validation_passed: boolean | null;
            /** Validation Checks */
            validation_checks: components["schemas"]["QuestionCheck"][];
            /** Generation Attempts */
            generation_attempts: components["schemas"]["GenerationAttempt"][];
            pedagogical_eval: components["schemas"]["PedagogicalEvaluation"] | null;
            /** Pedagogical Error Message */
            pedagogical_error_message: string | null;
            /** Custom Results */
            custom_results?: components["schemas"]["CustomJudgeResult"][];
            judge_trust?: components["schemas"]["TrustReport"] | null;
            personalization: components["schemas"]["PersonalizationEvidence"] | null;
            /** Original Prompt */
            original_prompt: string | null;
            /** Original Reference Solution */
            original_reference_solution: string | null;
            /** Original Tests */
            original_tests: string | null;
            /** Original Figure */
            original_figure?: {
                [key: string]: unknown;
            } | null;
            /** Reviews */
            reviews: components["schemas"]["ReviewOut"][];
            /** Borderline Notes */
            borderline_notes?: string[];
            /** Figure Copies */
            figure_copies?: components["schemas"]["FigureCopyOut"][];
            /** Figure Program */
            figure_program?: string | null;
        };
        /**
         * QuestionKind
         * @description How a question is scored.
         *
         *     ``TESTABLE_PROGRAM``: score = passed_tests / total_tests * 100.
         *     ``DISCRETE``: naturally discrete, scored 0 or 100.
         * @enum {string}
         */
        QuestionKind: "testable_program" | "discrete";
        /** QuestionListResponse */
        QuestionListResponse: {
            /** Questions */
            questions: components["schemas"]["QuestionSummary"][];
            /** Status Counts */
            status_counts: {
                [key: string]: number;
            };
            /** Curriculum Version Counts */
            curriculum_version_counts: {
                [key: string]: number;
            };
            /** Total */
            total: number;
            /** Status */
            status?: components["schemas"]["QuestionStatus"][] | null;
            /** Curriculum Version Id */
            curriculum_version_id?: number | null;
            /** Topic Id */
            topic_id?: number[] | null;
            /** Run Id */
            run_id?: string | null;
            /** Blueprint Id */
            blueprint_id?: string[] | null;
        };
        /** QuestionSetListResponse */
        QuestionSetListResponse: {
            /** Sets */
            sets: components["schemas"]["QuestionSetOut"][];
            /** Total */
            total: number;
        };
        /**
         * QuestionSetOut
         * @description One frozen set of approved questions.
         *
         *     ``question_count`` is what was frozen; ``member_count`` is what is still
         *     there. They differ only if a member question was deleted, and publishing
         *     both is what makes that visible rather than silently rewriting the set's
         *     size.
         */
        QuestionSetOut: {
            /** Id */
            id: number;
            /** Label */
            label: string;
            /** Notes */
            notes: string | null;
            /** Curriculum Version Id */
            curriculum_version_id: number | null;
            /** Question Count */
            question_count: number;
            /** Member Count */
            member_count: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Question Ids */
            question_ids: number[];
            /**
             * Is Prod
             * @default false
             */
            is_prod: boolean;
        };
        /**
         * QuestionSetupOut
         * @description A saved setup, with its newest round.
         */
        QuestionSetupOut: {
            /** Id */
            id: number;
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Approved Styles */
            approved_styles: components["schemas"]["SubtopicStyles"][];
            /** Cell Targets */
            cell_targets: components["schemas"]["CellTarget"][];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            latest_round: components["schemas"]["GenerationRoundOut"] | null;
        };
        /**
         * QuestionStatus
         * @description Lifecycle of a generated question through validation and review.
         * @enum {string}
         */
        QuestionStatus: "generated" | "validation_passed" | "validation_failed" | "approved" | "rejected" | "hidden";
        /**
         * QuestionStyle
         * @description One style in a subject's library.
         *
         *     ``id`` is stable and namespaced by subject (``py.trace_output``): it is stored on every
         *     question generated in this style and on every approved setup, so renaming a style must not
         *     change it.
         */
        QuestionStyle: {
            /** Id */
            id: string;
            /** Subject */
            subject: string;
            /** Name */
            name: string;
            /** Summary */
            summary: string;
            /** Blueprint Id */
            blueprint_id?: string | null;
            question_type?: components["schemas"]["QuestionType"] | null;
            /** Difficulty Range */
            difficulty_range: components["schemas"]["Difficulty"][];
            /** Checked By */
            checked_by: string;
            /** Applies To */
            applies_to?: string[];
            /**
             * Figure
             * @default none
             * @enum {string}
             */
            figure: "none" | "diagram" | "chart" | "computed";
            /** Examples */
            examples: [
                components["schemas"]["ExampleQuestion"],
                components["schemas"]["ExampleQuestion"]
            ];
            /**
             * Response Type
             * @description How a question of this style is answered, so a style card picks the response's
             *     review for its examples' answer keys. Output only: never written to a style file.
             */
            readonly response_type: ("multiple_choice" | "multiple_select" | "true_false" | "short_text" | "numeric" | "equation" | "ordering" | "code_editor") | null;
        };
        /**
         * QuestionSummary
         * @description One generated question, without its solution, tests or reports.
         */
        QuestionSummary: {
            /** Id */
            id: number;
            /** Prompt */
            prompt: string;
            kind: components["schemas"]["QuestionKind"];
            question_type: components["schemas"]["QuestionType"] | null;
            /** Blueprint Id */
            blueprint_id?: string | null;
            /** Response Type */
            response_type?: ("multiple_choice" | "multiple_select" | "true_false" | "short_text" | "numeric" | "equation" | "ordering" | "code_editor") | null;
            difficulty: components["schemas"]["Difficulty"];
            status: components["schemas"]["QuestionStatus"];
            /** Curriculum Version Id */
            curriculum_version_id: number | null;
            /** Topic Id */
            topic_id: number | null;
            /** Subtopic Ids */
            subtopic_ids: number[];
            generator_kind: components["schemas"]["GeneratorKind"];
            /** Generator Name */
            generator_name: string;
            /** Generator Version */
            generator_version: string;
            /** Generator Label */
            generator_label: string;
            instruction: components["schemas"]["InstructionStamp"] | null;
            /** Validation Passed */
            validation_passed: boolean | null;
            /** Priority */
            priority: number;
            /** Times Used */
            times_used: number;
            /** Is Edited */
            is_edited: boolean;
            /** Regenerated From Question Id */
            regenerated_from_question_id: number | null;
            /** Possible Duplicate Of */
            possible_duplicate_of: components["schemas"]["PossibleDuplicateOut"][];
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Updated At */
            updated_at: string | null;
            /** Style Id */
            style_id?: string | null;
            /** Round Id */
            round_id?: number | null;
            /** Target Subtopic Id */
            target_subtopic_id?: number | null;
            /** Trust Provenance */
            trust_provenance?: string | null;
            /**
             * Live Generated
             * @default false
             */
            live_generated: boolean;
            /**
             * Audit
             * @default false
             */
            audit: boolean;
            /** Audit Metric */
            audit_metric?: string | null;
            /** Audit Reason */
            audit_reason?: string | null;
            /** Solve Flag */
            solve_flag?: string | null;
            /** Figure */
            figure?: (components["schemas"]["DiagramFigure"] | components["schemas"]["ChartFigure"] | components["schemas"]["ComputedFigure"]) | null;
        };
        /**
         * QuestionTaxonomy
         * @description Display names for the ids a question carries, resolved where possible.
         */
        QuestionTaxonomy: {
            /** Curriculum */
            curriculum: string;
            /** Topic */
            topic: string;
            /** Subtopics */
            subtopics: string[];
        };
        /**
         * QuestionType
         * @description Assessment format (independent of scoring mode).
         * @enum {string}
         */
        QuestionType: "multiple_choice" | "true_false" | "output_prediction" | "code_completion" | "debugging" | "parsons" | "coding" | "numeric_response" | "equation_response";
        /** QuestionTypeGroupOut */
        QuestionTypeGroupOut: {
            /** Id */
            id: string;
            /** Title */
            title: string;
            /** Hint */
            hint: string;
        };
        /** QuestionTypeOut */
        QuestionTypeOut: {
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Widget */
            widget: string;
            /** Group */
            group: string;
            /** Graded By */
            graded_by: string[];
            /** Also Needs */
            also_needs: string[];
            /** Offerable */
            offerable: boolean;
            /** Ai Graded */
            ai_graded: boolean;
        };
        /**
         * QuestionVisibilityResponse
         * @description ``GET /api/question-visibility``: approved and hidden questions (ADR-070).
         *
         *     ``by_style`` and ``by_type`` cover the whole course; ``by_cell`` only the taxonomy named
         *     by ``curriculum_version_id`` (empty when none is named).
         */
        QuestionVisibilityResponse: {
            /** By Style */
            by_style: components["schemas"]["StyleVisibilityCount"][];
            /** By Type */
            by_type: components["schemas"]["TypeVisibilityCount"][];
            /** By Cell */
            by_cell: components["schemas"]["CellVisibilityCount"][];
        };
        /**
         * QuizAnswerOut
         * @description The mark, by the type's own grader, and everything needed to review the answer.
         *
         *     A study pre-test or post-test answer comes back unmarked (:meth:`withheld`, ADR-106).
         */
        QuizAnswerOut: {
            /** Score */
            score: number | null;
            /** Correct */
            correct: boolean | null;
            /** Passed Tests */
            passed_tests?: number | null;
            /** Total Tests */
            total_tests?: number | null;
            /** Detail */
            detail?: string | null;
            /** Explanation */
            explanation: string;
            /** Content */
            content: {
                [key: string]: unknown;
            };
            /**
             * Already Answered
             * @default false
             */
            already_answered: boolean;
            /** Recorded Answer */
            recorded_answer?: string | null;
        };
        /**
         * QuizAnswerRequest
         * @description The student's answer in the form the adaptive classroom submits it for the type.
         */
        QuizAnswerRequest: {
            /** Answer */
            answer: string;
            /** Seconds On Question */
            seconds_on_question?: number | null;
        };
        /**
         * QuizDetailOut
         * @description The quiz with its syllabus tree and every question, answer key included (professor).
         */
        QuizDetailOut: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "published";
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Curriculum Label */
            curriculum_label: string;
            /** Question Count */
            question_count: number;
            /** Subtopic Count */
            subtopic_count: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Published At */
            published_at: string | null;
            /** Topics */
            topics: components["schemas"]["QuizTopicOut"][];
            /** Questions */
            questions: components["schemas"]["QuizQuestionOut"][];
        };
        /** QuizListOut */
        QuizListOut: {
            /** Quizzes */
            quizzes: components["schemas"]["QuizSummaryOut"][];
        };
        /**
         * QuizQuestionIn
         * @description One question under one subtopic of the quiz's syllabus: of a registered ``direct``
         *     blueprint (ADR-086) or of a built legacy question type. Exactly one of the two is named.
         *
         *     ``content`` is that blueprint's (or type's) draft without the taxonomy claim: the same
         *     fields a bank question of it stores (``prompt``, ``explanation``, the ``stimulus`` when the
         *     blueprint has one, and the response's answer fields, e.g. ``options`` +
         *     ``correct_option_index``). A blueprint question is validated against the blueprint's
         *     composed draft model and its deterministic stages 2-4 (stimulus, response + gradable,
         *     cross-checks) when saved; a legacy one against its type's schema and authoring checks.
         */
        QuizQuestionIn: {
            /** Subtopic Id */
            subtopic_id: number;
            question_type?: components["schemas"]["QuestionType"] | null;
            /** Blueprint Id */
            blueprint_id?: string | null;
            /** Content */
            content: {
                [key: string]: unknown;
            };
            difficulty?: components["schemas"]["Difficulty"] | null;
        };
        /**
         * QuizQuestionOut
         * @description A question as the professor edits it: its type and full content, answer key included.
         */
        QuizQuestionOut: {
            /** Id */
            id: number;
            /** Subtopic Id */
            subtopic_id: number;
            /** Position */
            position: number;
            question_type: components["schemas"]["QuestionType"];
            /** Blueprint Id */
            blueprint_id?: string | null;
            /** Prompt */
            prompt: string;
            /** Content */
            content: {
                [key: string]: unknown;
            };
            /** Explanation */
            explanation: string;
            difficulty?: components["schemas"]["Difficulty"] | null;
        };
        /** QuizSubtopicOut */
        QuizSubtopicOut: {
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Description */
            description: string | null;
            /** Question Count */
            question_count: number;
            /** Difficulty Counts */
            difficulty_counts?: {
                [key: string]: number;
            };
        };
        /** QuizSummaryOut */
        QuizSummaryOut: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "published";
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Curriculum Label */
            curriculum_label: string;
            /** Question Count */
            question_count: number;
            /** Subtopic Count */
            subtopic_count: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Updated At
             * Format: date-time
             */
            updated_at: string;
            /** Published At */
            published_at: string | null;
        };
        /** QuizTopicOut */
        QuizTopicOut: {
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Description */
            description: string | null;
            /** Question Count */
            question_count: number;
            /** Subtopics */
            subtopics: components["schemas"]["QuizSubtopicOut"][];
        };
        /** ReasonCount */
        ReasonCount: {
            code: components["schemas"]["RejectionReason"];
            /** Label */
            label: string;
            /** Count */
            count: number;
        };
        /**
         * RecipeCheck
         * @description A generation-time check a block of the recipe must pass (Task 23).
         * @enum {string}
         */
        RecipeCheck: "html_loads" | "trace_matches";
        /**
         * RecipeInput
         * @description What the generator hands the model besides the recipe's prompt.
         * @enum {string}
         */
        RecipeInput: "subtopic" | "chunks" | "code";
        /**
         * RecipeTool
         * @description A tool whose output a block embeds as-is (Task 20).
         * @enum {string}
         */
        RecipeTool: "python_trace" | "video_clip";
        /** RegenerateQuestionResponse */
        RegenerateQuestionResponse: {
            /** Question Id */
            question_id: number;
            /** Regenerated From Question Id */
            regenerated_from_question_id: number;
            question: components["schemas"]["QuestionSummary"];
        };
        /**
         * RegenerateRunTarget
         * @description A new question from an existing one, with instructor feedback (ADR-002).
         */
        RegenerateRunTarget: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "regenerate";
            /** Question Id */
            question_id: number;
            /** Feedback */
            feedback: string;
            /** Professor Id */
            professor_id?: number | null;
        };
        /**
         * RejectionReason
         * @description Structured professor rationale for reject or edit decisions.
         * @enum {string}
         */
        RejectionReason: "technically_incorrect" | "incorrect_answer" | "incorrect_tests" | "not_grounded_in_source" | "wrong_topic_subtopic" | "too_easy" | "too_difficult" | "ambiguous" | "poor_wording" | "poor_distractors" | "poor_tests" | "not_pedagogically_useful" | "too_similar_repetitive" | "figure_mismatch" | "other";
        /**
         * ResumeStudentRequest
         * @description A returning browser identifying itself against one classroom link.
         */
        ResumeStudentRequest: {
            /** Resume Token */
            resume_token: string;
            /** Set Version Id */
            set_version_id: number;
        };
        /**
         * RetrievedChunkOut
         * @description One chunk returned by semantic retrieval.
         */
        RetrievedChunkOut: {
            /** Chunk Id */
            chunk_id: string;
            /** Book Id */
            book_id: number;
            /** Book Title */
            book_title: string;
            /** Heading Path */
            heading_path: string[];
            /** Page Start */
            page_start: number | null;
            /** Page End */
            page_end: number | null;
            /** Score */
            score: number;
            /** Snippet */
            snippet: string;
        };
        /**
         * ReviewDecision
         * @description A professor's verdict on a generated question.
         *
         *     ``EDIT`` means approved-with-changes; the generated original is always
         *     retained alongside the edit (see ``docs/DECISIONS.md``).
         * @enum {string}
         */
        ReviewDecision: "approve" | "reject" | "edit";
        /** ReviewListResponse */
        ReviewListResponse: {
            /** Reviews */
            reviews: components["schemas"]["ReviewOut"][];
            /** Total */
            total: number;
        };
        /**
         * ReviewOut
         * @description One immutable review record.
         */
        ReviewOut: {
            /** Id */
            id: number;
            /** Question Id */
            question_id: number;
            decision: components["schemas"]["ReviewDecision"];
            /** Reasons */
            reasons: components["schemas"]["RejectionReason"][];
            /** Reason Labels */
            reason_labels: string[];
            /** Comment */
            comment: string | null;
            /** Changed Fields */
            changed_fields: string[];
            /** Professor Id */
            professor_id: number | null;
            /** Reviewed Generator Name */
            reviewed_generator_name: string | null;
            /** Reviewed Generator Version */
            reviewed_generator_version: string | null;
            /** Generator Label */
            generator_label: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            outcome?: components["schemas"]["ReviewOutcomeOut"] | null;
            corrected_difficulty?: components["schemas"]["Difficulty"] | null;
            /** Corrected Subtopic Ids */
            corrected_subtopic_ids?: number[] | null;
        };
        /**
         * ReviewOutcomeOut
         * @description What the system did with one review the moment it landed (ADR-037).
         */
        ReviewOutcomeOut: {
            cell: components["schemas"]["QuadrantCell"];
            judge: components["schemas"]["CalibrationLabel"];
            professor: components["schemas"]["CalibrationLabel"];
            /** Attributed Metrics */
            attributed_metrics: components["schemas"]["JudgeMetricId"][];
            /** Attributed Labels */
            attributed_labels: string[];
            /** Held Out */
            held_out: boolean;
            /** Action */
            action: string;
            /**
             * Instruction Refreshed
             * @default false
             */
            instruction_refreshed: boolean;
            /** Refresh Error */
            refresh_error?: string | null;
            /** Refresh Rule Count */
            refresh_rule_count?: number | null;
            /** Judges Refreshed */
            judges_refreshed?: components["schemas"]["JudgeMetricId"][];
        };
        /**
         * ReviewQueueResponse
         * @description The next question to review, with enough counts to show progress.
         */
        ReviewQueueResponse: {
            /**
             * Mode
             * @enum {string}
             */
            mode: "all" | "scoreable";
            /** Total */
            total: number;
            /** Reviewed */
            reviewed: number;
            /** Remaining */
            remaining: number;
            /** Scoreable Remaining */
            scoreable_remaining: number;
            question: components["schemas"]["QuestionDetail"] | null;
        };
        /**
         * ReviewRequest
         * @description A professor verdict.
         *
         *     ``prompt`` / ``reference_solution`` / ``tests`` are only read for an ``edit``
         *     decision; the generated original is never overwritten (ADR-002).
         */
        ReviewRequest: {
            decision: components["schemas"]["ReviewDecision"];
            /** Reasons */
            reasons?: components["schemas"]["RejectionReason"][];
            /** Comment */
            comment?: string | null;
            /** Prompt */
            prompt?: string | null;
            /** Reference Solution */
            reference_solution?: string | null;
            /** Tests */
            tests?: string | null;
            /** Figure */
            figure?: {
                [key: string]: unknown;
            } | null;
            /** Professor Id */
            professor_id?: number | null;
            corrected_difficulty?: components["schemas"]["Difficulty"] | null;
            /** Corrected Subtopic Ids */
            corrected_subtopic_ids?: number[] | null;
        };
        /** ReviewStatsResponse */
        ReviewStatsResponse: {
            /** Reviewed */
            reviewed: number;
            /** Approved */
            approved: number;
            /** Rejected */
            rejected: number;
            /** Edited */
            edited: number;
            /** Reason Distribution */
            reason_distribution: components["schemas"]["ReasonCount"][];
        };
        /**
         * RoleSettingsResponse
         * @description One role's effective model settings. The key is only ever masked.
         */
        RoleSettingsResponse: {
            role: components["schemas"]["ModelRole"];
            /** Provider */
            provider: string;
            /** Model */
            model: string;
            /** Base Url */
            base_url: string | null;
            /** Api Key Masked */
            api_key_masked: string | null;
            /** Sources */
            sources: {
                [key: string]: "db" | "env";
            };
            /** Configured */
            configured: boolean;
            /** Testable */
            testable: boolean;
            switch?: components["schemas"]["EmbeddingSwitchOut"] | null;
        };
        /** RoleSettingsSave */
        RoleSettingsSave: {
            /** Provider */
            provider?: string | null;
            /** Model */
            model?: string | null;
            /** Base Url */
            base_url?: string | null;
            /** Api Key */
            api_key?: string | null;
            /**
             * Clear Api Key
             * @default false
             */
            clear_api_key: boolean;
            /** Test Token */
            test_token: string;
        };
        /**
         * RoleSettingsUpdate
         * @description A role's settings to test or save. ``null`` means "use .env" for that field.
         */
        RoleSettingsUpdate: {
            /** Provider */
            provider?: string | null;
            /** Model */
            model?: string | null;
            /** Base Url */
            base_url?: string | null;
            /** Api Key */
            api_key?: string | null;
            /**
             * Clear Api Key
             * @default false
             */
            clear_api_key: boolean;
        };
        /**
         * RoundStatus
         * @description Lifecycle of one generation round of a question setup.
         *
         *     A round runs in the background (the ``/api/*`` proxy would time out on a synchronous
         *     one), so the client polls it until it reaches ``DONE`` or ``FAILED``.
         * @enum {string}
         */
        RoundStatus: "queued" | "running" | "done" | "failed";
        /** RouteUpdate */
        RouteUpdate: {
            /**
             * Route
             * @enum {string}
             */
            route: "openrouter" | "azure" | "openai" | "anthropic" | "xai" | "deepseek" | "custom";
        };
        /** RunCodeOut */
        RunCodeOut: {
            /** Stdout */
            stdout: string;
            /** Stderr */
            stderr: string;
            /** Exit Code */
            exit_code: number | null;
            /** Timed Out */
            timed_out: boolean;
            /**
             * Truncated
             * @default false
             */
            truncated: boolean;
        };
        /** RunCodeRequest */
        RunCodeRequest: {
            /** Code */
            code: string;
            /**
             * Stdin
             * @default
             */
            stdin: string;
        };
        /**
         * SaveSetupRequest
         * @description ``POST /api/setup``: the professor's approved setup.
         *
         *     ``cell_targets`` is the suggester's, passed back unchanged -- the professor does not edit
         *     counts. A subtopic with no approved styles is simply absent from ``approved_styles``.
         */
        SaveSetupRequest: {
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Approved Styles */
            approved_styles: components["schemas"]["SubtopicStyles"][];
            /** Cell Targets */
            cell_targets: components["schemas"]["CellTarget"][];
            /**
             * Round Size
             * @default 10
             */
            round_size: number;
            /**
             * Generate
             * @default true
             */
            generate: boolean;
        };
        /**
         * SaveSetupResponse
         * @description The saved setup and the round it started, if any.
         */
        SaveSetupResponse: {
            /** Setup Id */
            setup_id: number;
            /** Round Id */
            round_id?: number | null;
        };
        /**
         * ServedQuestionOut
         * @description One question as the student sees it.
         *
         *     Every presentable field is listed explicitly. The stored ``content`` is never
         *     published as-is, because it holds the answer -- ``correct_option_index``,
         *     ``correct_answer``, ``expected``, ``correct_order``, ``reference_solution`` and the
         *     rest all live there. The fields come from one whitelist
         *     (:func:`app.assessment.serving.student_payload`), shared with static quizzes, so adding a
         *     blueprint or a response cannot leak its answer by default.
         */
        ServedQuestionOut: {
            /** Training Session Id */
            training_session_id: number;
            /** Attempt Id */
            attempt_id: number;
            /** Ordinal */
            ordinal: number;
            /** Resumed */
            resumed: boolean;
            /** Fallback Used */
            fallback_used: boolean;
            /**
             * Live
             * @default false
             */
            live: boolean;
            requested_difficulty: components["schemas"]["Difficulty"];
            served_difficulty: components["schemas"]["Difficulty"];
            /** Subtopic Id */
            subtopic_id: number | null;
            /** Subtopic Name */
            subtopic_name: string | null;
            /** Question Id */
            question_id: number;
            question_type: components["schemas"]["QuestionType"] | null;
            /** Blueprint Id */
            blueprint_id?: string | null;
            /** Response Type */
            response_type?: ("multiple_choice" | "multiple_select" | "true_false" | "short_text" | "numeric" | "equation" | "ordering" | "code_editor") | null;
            /** Prompt */
            prompt: string;
            /** Stimulus */
            stimulus?: (components["schemas"]["CodeStimulus"] | components["schemas"]["DiagramStimulus"] | components["schemas"]["ChartStimulus"] | components["schemas"]["TableStimulus"] | components["schemas"]["SvgStimulus"]) | null;
            /** Options */
            options?: string[] | null;
            /**
             * Multi Select
             * @default false
             */
            multi_select: boolean;
            /** Code */
            code?: string | null;
            /** Blocks */
            blocks?: components["schemas"]["ParsonsBlockOut"][] | null;
            /**
             * Allow Indent
             * @default true
             */
            allow_indent: boolean;
            /** Starter Code */
            starter_code?: string | null;
            /** Code Language */
            code_language?: string | null;
            /** Answer Hint */
            answer_hint?: string | null;
            /** Figure */
            figure?: (components["schemas"]["DiagramFigure"] | components["schemas"]["ChartFigure"] | components["schemas"]["ComputedFigure"]) | null;
            /** Takes Unit */
            takes_unit?: boolean | null;
            /** Preteach Blocks */
            preteach_blocks?: components["schemas"]["StudentTutorialBlockOut"][];
        };
        /**
         * SetQuestionVisibilityRequest
         * @description Hide approved questions from students, or show hidden ones again (ADR-070).
         *
         *     Name ``style_ids`` or ``question_types``, not both. ``subtopic_id`` narrows to questions
         *     tagged with that subtopic; without it the whole course.
         */
        SetQuestionVisibilityRequest: {
            /** Hidden */
            hidden: boolean;
            /** Style Ids */
            style_ids?: string[];
            /** Question Types */
            question_types?: components["schemas"]["QuestionType"][];
            /** Subtopic Id */
            subtopic_id?: number | null;
        };
        /** SetQuestionVisibilityResponse */
        SetQuestionVisibilityResponse: {
            /** Changed */
            changed: number;
        };
        /** SettingsTestResponse */
        SettingsTestResponse: {
            /** Ok */
            ok: boolean;
            /** Error */
            error?: string | null;
            /** Dimension */
            dimension?: number | null;
            /** Test Token */
            test_token?: string | null;
        };
        /**
         * SetupCellsRunTarget
         * @description The next round of a question setup, for cells still below target (``POST /rounds``).
         */
        SetupCellsRunTarget: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "setup_cells";
            /** Setup Id */
            setup_id: number;
            /**
             * Size
             * @default 10
             */
            size: number;
        };
        /** SetupStepOut */
        SetupStepOut: {
            /** Key */
            key: string;
            /** Done */
            done: boolean;
        };
        /**
         * SetupSuggestion
         * @description What ``suggest_setup`` returns: styles per subtopic and a target per cell.
         */
        SetupSuggestion: {
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Subject */
            subject: string;
            /** Subtopics */
            subtopics: components["schemas"]["SubtopicStyleSuggestion"][];
            /** Cell Targets */
            cell_targets: components["schemas"]["CellTarget"][];
        };
        /**
         * SkippedRunTarget
         * @description A gap target the run did not generate for, and why.
         */
        SkippedRunTarget: {
            /** Subtopic Id */
            subtopic_id: number;
            difficulty: components["schemas"]["Difficulty"];
            /** Reason */
            reason: string;
        };
        /**
         * SourceFormat
         * @description The format a book was imported from.
         *
         *     PDF, DOCX and PPTX are parsed into chunks (``app.ingestion.parsing``). ``BOOK_JSON``
         *     is the retired book JSON document (Task 10): no longer accepted, kept so older
         *     book rows still read.
         * @enum {string}
         */
        SourceFormat: "book_json" | "book_pdf" | "book_docx" | "book_pptx" | "youtube";
        /** StartTrainingSessionRequest */
        StartTrainingSessionRequest: {
            /** Student Id */
            student_id: number;
            /** Set Version Id */
            set_version_id: number;
            /** Focus Topic Id */
            focus_topic_id?: number | null;
        };
        /**
         * StudentIdentityOut
         * @description A learner plus the token their browser keeps to come back as them.
         *
         *     Returned only from enrolment and resume -- the two calls a student's own
         *     browser makes. The professor-facing :class:`StudentOut` never carries the
         *     token.
         */
        StudentIdentityOut: {
            /** Id */
            id: number;
            /** Display Name */
            display_name: string;
            /** Email */
            email: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Resume Token */
            resume_token: string;
        };
        /**
         * StudentListResponse
         * @description A page of the roster. ``total`` counts the learners matching the filters,
         *     not the page, so the client can render page controls.
         */
        StudentListResponse: {
            /** Students */
            students: components["schemas"]["StudentRosterRowOut"][];
            /** Total */
            total: number;
            /**
             * Page
             * @default 1
             */
            page: number;
            /**
             * Page Size
             * @default 20
             */
            page_size: number;
        };
        /**
         * StudentOut
         * @description One learner. No credentials: there is no authentication (ADR-041).
         */
        StudentOut: {
            /** Id */
            id: number;
            /** Display Name */
            display_name: string;
            /** Email */
            email: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Answered Count
             * @default 0
             */
            answered_count: number;
        };
        /**
         * StudentProgressOut
         * @description Everything measured about one learner.
         *
         *     ``topics`` and ``subtopics`` list only what has actually been scored. State
         *     rows are created on first touch (ADR-041), so an untouched subtopic has no
         *     row and appears here as nothing rather than as a fabricated starting value.
         */
        StudentProgressOut: {
            student: components["schemas"]["StudentOut"];
            /** Answered */
            answered: number;
            /** Average Score */
            average_score: number | null;
            /** Topics */
            topics: components["schemas"]["TopicMasteryOut"][];
            /** Subtopics */
            subtopics: components["schemas"]["SubtopicWeaknessOut"][];
            /** Recent Attempts */
            recent_attempts: components["schemas"]["AttemptOut"][];
            /** Sessions */
            sessions: components["schemas"]["TrainingSessionOut"][];
        };
        /** StudentQuizCardOut */
        StudentQuizCardOut: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** Question Count */
            question_count: number;
            /** Topic Count */
            topic_count: number;
        };
        /** StudentQuizListOut */
        StudentQuizListOut: {
            /** Course Name */
            course_name: string;
            /** Quizzes */
            quizzes: components["schemas"]["StudentQuizCardOut"][];
        };
        /** StudentQuizOut */
        StudentQuizOut: {
            /** Id */
            id: number;
            /** Title */
            title: string;
            /** Description */
            description: string | null;
            /** Course Id */
            course_id: number;
            /** Course Name */
            course_name: string;
            /** Question Count */
            question_count: number;
            /** Topics */
            topics: components["schemas"]["QuizTopicOut"][];
            /**
             * Levelled
             * @default false
             */
            levelled: boolean;
        };
        /**
         * StudentQuizQuestionOut
         * @description What a student sees before answering: the shared student whitelist
         *     (:func:`app.assessment.serving.student_payload`), the same fields the adaptive classroom
         *     serves. No answer field, ever.
         */
        StudentQuizQuestionOut: {
            /** Id */
            id: number;
            question_type: components["schemas"]["QuestionType"];
            /** Blueprint Id */
            blueprint_id?: string | null;
            /** Response Type */
            response_type?: ("multiple_choice" | "multiple_select" | "true_false" | "short_text" | "numeric" | "equation" | "ordering" | "code_editor") | null;
            /** Prompt */
            prompt: string;
            /** Stimulus */
            stimulus?: (components["schemas"]["CodeStimulus"] | components["schemas"]["DiagramStimulus"] | components["schemas"]["ChartStimulus"] | components["schemas"]["TableStimulus"] | components["schemas"]["SvgStimulus"]) | null;
            /** Options */
            options?: string[] | null;
            /**
             * Multi Select
             * @default false
             */
            multi_select: boolean;
            /** Code */
            code?: string | null;
            /** Blocks */
            blocks?: {
                [key: string]: unknown;
            }[] | null;
            /**
             * Allow Indent
             * @default true
             */
            allow_indent: boolean;
            /** Starter Code */
            starter_code?: string | null;
            /** Code Language */
            code_language?: string | null;
            /** Answer Hint */
            answer_hint?: string | null;
            /** Figure */
            figure?: {
                [key: string]: unknown;
            } | null;
            /** Takes Unit */
            takes_unit?: boolean | null;
            difficulty?: components["schemas"]["Difficulty"] | null;
            /** Subtopic Id */
            subtopic_id?: number | null;
        };
        /**
         * StudentResumeOut
         * @description Who a resume token belongs to, and the run to drop them back into if any.
         */
        StudentResumeOut: {
            student: components["schemas"]["StudentIdentityOut"];
            active_session: components["schemas"]["TrainingSessionOut"] | null;
        };
        /**
         * StudentRosterRowOut
         * @description One learner as the roster table shows them.
         *
         *     Carries the attempt aggregates the roster used to derive on the client from
         *     a per-student progress fetch: the average, the answered count, when they were
         *     last active, and the running-average series the row sparkline draws.
         */
        StudentRosterRowOut: {
            /** Id */
            id: number;
            /** Display Name */
            display_name: string;
            /** Email */
            email: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /**
             * Answered Count
             * @default 0
             */
            answered_count: number;
            /** Average Score */
            average_score?: number | null;
            /** Last Activity At */
            last_activity_at?: string | null;
            /** Score Series */
            score_series?: number[];
        };
        /**
         * StudentTopicQuizOut
         * @description A topic's questions for Learn, every subtopic's together, without the answer key.
         */
        StudentTopicQuizOut: {
            /** Quiz Id */
            quiz_id: number;
            /** Quiz Title */
            quiz_title: string;
            /** Topic Id */
            topic_id: number;
            /** Topic Name */
            topic_name: string;
            /** Questions */
            questions: components["schemas"]["StudentQuizQuestionOut"][];
            /** Slots */
            slots?: {
                [key: string]: number;
            }[];
        };
        /**
         * StudentTutorialBlockOut
         * @description A tutorial block as a student sees it: what to draw, nothing about how it was made.
         */
        StudentTutorialBlockOut: {
            /** Id */
            id: number;
            /** Recipe Id */
            recipe_id: string;
            guidance_level: components["schemas"]["GuidanceLevel"];
            renderer: components["schemas"]["TutorialRenderer"];
            /** Payload */
            payload: {
                [key: string]: unknown;
            };
        };
        /** StudyForgotPasswordRequest */
        StudyForgotPasswordRequest: {
            /** Email */
            email: string;
        };
        /** StudyLearnerOut */
        StudyLearnerOut: {
            /** Student Id */
            student_id: number;
            /** Resume Token */
            resume_token: string;
        };
        /** StudyLoginRequest */
        StudyLoginRequest: {
            /** Login */
            login: string;
            /** Password */
            password: string;
        };
        /** StudyMembershipOut */
        StudyMembershipOut: {
            /** Course Id */
            course_id: number;
            participant: components["schemas"]["StudyParticipantOut"];
        };
        /** StudyParticipantOut */
        StudyParticipantOut: {
            /** Code */
            code: string;
            /** Username */
            username: string;
            /** Email */
            email: string;
            /**
             * Arm
             * @enum {string}
             */
            arm: "adaptive" | "static";
            /** Steps */
            steps: {
                [key: string]: boolean;
            };
            /** Display Name */
            display_name?: string | null;
        };
        /** StudyProfileRequest */
        StudyProfileRequest: {
            /** Display Name */
            display_name: string;
        };
        /** StudyResetPasswordRequest */
        StudyResetPasswordRequest: {
            /** Token */
            token: string;
            /** Password */
            password: string;
        };
        /** StudySignupRequest */
        StudySignupRequest: {
            /** Username */
            username: string;
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
        };
        /** StudyStepRequest */
        StudyStepRequest: {
            /**
             * Done
             * @default true
             */
            done: boolean;
        };
        /**
         * StyleListResponse
         * @description ``GET /api/styles``: one subject's style library, then the course's own styles.
         */
        StyleListResponse: {
            /** Subject */
            subject: string;
            /** Styles */
            styles: components["schemas"]["QuestionStyle"][];
            /** Course Style Ids */
            course_style_ids?: string[];
        };
        /**
         * StyleTrustOut
         * @description One (taxonomy, style) scope: whether its questions skip review, and why not.
         */
        StyleTrustOut: {
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Style Id */
            style_id: string;
            /** Style Name */
            style_name: string | null;
            /** Trusted */
            trusted: boolean;
            /** Metrics */
            metrics: {
                [key: string]: components["schemas"]["MetricTrustOut"];
            };
        };
        /** StyleVisibilityCount */
        StyleVisibilityCount: {
            /** Style Id */
            style_id: string;
            /** Approved */
            approved: number;
            /** Hidden */
            hidden: number;
        };
        /** SubjectPresetOut */
        SubjectPresetOut: {
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Description */
            description: string;
            /** Default Types */
            default_types: string[];
            /** Coming Soon Types */
            coming_soon_types: string[];
            /** Primary Groups */
            primary_groups: string[];
            /** Examples */
            examples: {
                [key: string]: string;
            };
            /**
             * Ready
             * @default true
             */
            ready: boolean;
        };
        /**
         * SubmitBatchRunRequest
         * @description Optional narrowing of a re-run to named questions.
         *
         *     Omitted means the whole eligible bank. Ineligible ids are dropped rather
         *     than rejected: the eligibility rule is ADR-024's, not the caller's to waive.
         */
        SubmitBatchRunRequest: {
            /** Question Ids */
            question_ids?: number[] | null;
        };
        /**
         * SubmitBatchRunResponse
         * @description What a submission did, including the one-off backfill it may have run.
         */
        SubmitBatchRunResponse: {
            run: components["schemas"]["JudgeBatchRunOut"];
            /** Submitted */
            submitted: number;
            /** Skipped */
            skipped: number;
            /** Backfilled */
            backfilled: number;
        };
        /**
         * SubtopicConfusion
         * @description One pair of disagreeing subtopic claims, and how often it occurred.
         */
        SubtopicConfusion: {
            /** Claimed Subtopic Ids */
            claimed_subtopic_ids: number[];
            /** Judge Subtopic Ids */
            judge_subtopic_ids: number[];
            /** Count */
            count: number;
        };
        /**
         * SubtopicCoverage
         * @description One subtopic's row of the grid, one cell per difficulty.
         */
        SubtopicCoverage: {
            /** Subtopic Id */
            subtopic_id: number;
            /** Subtopic Name */
            subtopic_name: string;
            /** Topic Id */
            topic_id: number;
            /** Topic Name */
            topic_name: string;
            /** Cells */
            cells?: components["schemas"]["CoverageCell"][];
        };
        /**
         * SubtopicDetail
         * @description One subtopic with its parent topic and any legacy evidence.
         */
        SubtopicDetail: {
            subtopic: components["schemas"]["SubtopicSummary"];
            topic: components["schemas"]["SubtopicParent"];
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Is Taxonomy Upload */
            is_taxonomy_upload: boolean;
            /** Candidate Labels */
            candidate_labels: string[];
            /** Grouping Reason */
            grouping_reason: string | null;
            confidence: components["schemas"]["ConceptConfidence"] | null;
            /** Evidence */
            evidence: components["schemas"]["SubtopicEvidenceOut"][];
            /** Book Count */
            book_count: number;
        };
        /**
         * SubtopicEvidenceOut
         * @description Legacy textbook evidence for a subtopic. Taxonomy uploads carry none.
         */
        SubtopicEvidenceOut: {
            /** Id */
            id: number;
            /** Book Id */
            book_id: number;
            /** Chunk Id */
            chunk_id: string | null;
            /** Section Id */
            section_id: number | null;
            /** Candidate Label */
            candidate_label: string;
            /** Definition */
            definition: string | null;
            /** Citation */
            citation: string;
            /** Quotes */
            quotes: string[];
        };
        /**
         * SubtopicParent
         * @description The topic a subtopic hangs from, without recursing into its siblings.
         */
        SubtopicParent: {
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Description */
            description: string | null;
            /** Stable Id */
            stable_id: string | null;
        };
        /**
         * SubtopicStyleSuggestion
         * @description The styles suggested for one subtopic, and why.
         */
        SubtopicStyleSuggestion: {
            /** Subtopic Id */
            subtopic_id: number;
            /** Style Ids */
            style_ids: string[];
            /** Reason */
            reason: string;
        };
        /**
         * SubtopicStyles
         * @description The styles approved for one subtopic.
         */
        SubtopicStyles: {
            /** Subtopic Id */
            subtopic_id: number;
            /** Style Ids */
            style_ids: string[];
        };
        /**
         * SubtopicSummary
         * @description One approved subtopic: the unit the adaptive engine tracks weakness for.
         */
        SubtopicSummary: {
            /** Id */
            id: number;
            /** Topic Id */
            topic_id: number;
            /** Stable Id */
            stable_id: string | null;
            /** Name */
            name: string;
            /** Description */
            description: string | null;
            /** Position */
            position: number;
            review_status: components["schemas"]["CurriculumItemStatus"];
        };
        /**
         * SubtopicWeaknessOut
         * @description One subtopic's weakness -- its weight in the roulette.
         */
        SubtopicWeaknessOut: {
            /** Subtopic Id */
            subtopic_id: number;
            /** Subtopic Name */
            subtopic_name: string;
            /** Topic Name */
            topic_name: string;
            /** Weakness */
            weakness: number;
            /** Observations */
            observations: number;
        };
        /**
         * SuggestSetupRequest
         * @description ``POST /api/setup/suggest``.
         */
        SuggestSetupRequest: {
            /** Curriculum Version Id */
            curriculum_version_id: number;
        };
        /** SvgStimulus */
        SvgStimulus: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "svg";
            /** File */
            file: string;
            /** Alt */
            alt: string;
            /**
             * Caption
             * @default
             */
            caption: string;
        };
        /** TableStimulus */
        TableStimulus: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "table";
            /** Columns */
            columns: string[];
            /** Rows */
            rows: string[][];
            /** Alt */
            alt: string;
            /**
             * Caption
             * @default
             */
            caption: string;
        };
        /**
         * TaxonomyDocumentGuide
         * @description Everything a professor needs to obtain a valid taxonomy document.
         *
         *     The prompt, the example and the field reference are rendered from the
         *     taxonomy contract itself, so a client that shows them cannot describe a
         *     document the validator would refuse.
         */
        TaxonomyDocumentGuide: {
            /** Schema Version */
            schema_version: string;
            /** Supported Extensions */
            supported_extensions: string[];
            /** Max Upload Mb */
            max_upload_mb: number;
            /** Prompt */
            prompt: string;
            /** Example Json */
            example_json: string;
            /** Fields */
            fields: components["schemas"]["FieldLimitOut"][];
            /**
             * Retains Upload
             * @default false
             */
            retains_upload: boolean;
        };
        /**
         * TaxonomyDraftRequest
         * @description What the professor tells the AI about the taxonomy they want (ADR-052).
         */
        TaxonomyDraftRequest: {
            /** Title */
            title: string;
            /** Description */
            description: string;
            /**
             * Audience
             * @default
             */
            audience: string;
            /**
             * Must Cover
             * @default
             */
            must_cover: string;
            /**
             * Leave Out
             * @default
             */
            leave_out: string;
            /**
             * Size
             * @default standard
             * @enum {string}
             */
            size: "compact" | "standard" | "detailed";
            /** Topic Count */
            topic_count?: number | null;
            /** Subtopic Count */
            subtopic_count?: number | null;
        };
        /**
         * TaxonomyDraftResponse
         * @description An AI-proposed taxonomy that has not been saved (ADR-052).
         */
        TaxonomyDraftResponse: {
            /** Drafted By */
            drafted_by: string;
            /** Document */
            document: {
                [key: string]: unknown;
            };
            /** Analysis */
            analysis: string;
            /** Out Of Scope */
            out_of_scope?: string[];
        };
        /** TaxonomyLinkListResponse */
        TaxonomyLinkListResponse: {
            /** Links */
            links: components["schemas"]["TaxonomyLinkOut"][];
        };
        /**
         * TaxonomyLinkOut
         * @description One taxonomy and the classroom link it has, if any (ADR-053).
         */
        TaxonomyLinkOut: {
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Label */
            label: string;
            /** Approved Question Count */
            approved_question_count: number;
            classroom: components["schemas"]["QuestionSetOut"] | null;
        };
        /**
         * TopicCoverage
         * @description One topic's rows, and what a professor would have to do about it.
         *
         *     The grouping the coverage page is read through. A professor decides what to
         *     write next a topic at a time -- a chunk teaches one topic, so a gap in
         *     another topic is not work they can act on in the same breath.
         */
        TopicCoverage: {
            /** Topic Id */
            topic_id: number;
            /** Topic Name */
            topic_name: string;
            /**
             * Approved Questions
             * @default 0
             */
            approved_questions: number;
            /** Subtopics */
            subtopics?: components["schemas"]["SubtopicCoverage"][];
        };
        /**
         * TopicMasteryOut
         * @description One topic's BKT state, and the difficulty it currently implies.
         */
        TopicMasteryOut: {
            /** Topic Id */
            topic_id: number;
            /** Topic Name */
            topic_name: string;
            /** P Known */
            p_known: number;
            band: components["schemas"]["MasteryBand"];
            next_difficulty: components["schemas"]["Difficulty"];
            /** Observations */
            observations: number;
        };
        /**
         * TopicOut
         * @description One topic: the unit BKT tracks mastery for.
         */
        TopicOut: {
            /** Id */
            id: number;
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Stable Id */
            stable_id: string | null;
            /** Name */
            name: string;
            /** Description */
            description: string | null;
            /** Position */
            position: number;
            review_status: components["schemas"]["CurriculumItemStatus"];
            /** Subtopics */
            subtopics: components["schemas"]["SubtopicSummary"][];
        };
        /** TrainingSessionListResponse */
        TrainingSessionListResponse: {
            /** Sessions */
            sessions: components["schemas"]["TrainingSessionOut"][];
            /** Total */
            total: number;
        };
        /**
         * TrainingSessionOut
         * @description One run against one frozen question set (ADR-036).
         */
        TrainingSessionOut: {
            /** Id */
            id: number;
            /** Student Id */
            student_id: number;
            /** Student Name */
            student_name: string | null;
            /** Set Version Id */
            set_version_id: number | null;
            /** Set Label */
            set_label: string | null;
            /** Rng Seed */
            rng_seed: number;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
            /** Ended At */
            ended_at: string | null;
            /** Served Count */
            served_count: number;
            /** Answered Count */
            answered_count: number;
            /** Focus Topic Id */
            focus_topic_id?: number | null;
            /** Focus Topic Name */
            focus_topic_name?: string | null;
            /** Question Limit */
            question_limit?: number | null;
        };
        /**
         * TreeSubtopic
         * @description One subtopic as the professor now wants it. ``id`` is absent for a new one.
         */
        TreeSubtopic: {
            /** Id */
            id?: number | null;
            /** Name */
            name: string;
            /**
             * Description
             * @default
             */
            description: string;
        };
        /**
         * TreeTopic
         * @description One topic as the professor now wants it, with its subtopics in the order they should read.
         */
        TreeTopic: {
            /** Id */
            id?: number | null;
            /** Name */
            name: string;
            /**
             * Description
             * @default
             */
            description: string;
            /** Subtopics */
            subtopics: components["schemas"]["TreeSubtopic"][];
        };
        /**
         * TreeUpdate
         * @description The whole tree of a version as it should be after the edit, and its label.
         *
         *     The size limits here are deliberately looser than the schema's: they only stop an absurd body
         *     from being read, and the real limits are applied by the taxonomy document, so that the
         *     refusal reads exactly as an upload's would.
         */
        TreeUpdate: {
            /** Label */
            label: string;
            /** Topics */
            topics: components["schemas"]["TreeTopic"][];
        };
        /**
         * TrendPointOut
         * @description One judge panel's agreement record.
         */
        TrendPointOut: {
            /** Rubric Version */
            rubric_version: string | null;
            /** N */
            n: number;
            /** First Seen */
            first_seen: string | null;
            /** Last Seen */
            last_seen: string | null;
            /** Confirmed Good */
            confirmed_good: number;
            /** Missed */
            missed: number;
            /** False Alarm */
            false_alarm: number;
            /** Confirmed Bad */
            confirmed_bad: number;
            /** Agreement */
            agreement: number | null;
            /** Auto Accept Precision */
            auto_accept_precision: number | null;
            /** Small Sample */
            small_sample: boolean;
            /** Metrics */
            metrics: components["schemas"]["MetricFaultsOut"][];
        };
        /** TrustReport */
        TrustReport: {
            /** Trusted */
            trusted: boolean;
            /** Eligible */
            eligible: boolean;
            /** Metrics */
            metrics: {
                [key: string]: components["schemas"]["MetricTrust"];
            };
            /** Scope Key */
            scope_key: string;
        };
        /**
         * TutorialBlockOut
         * @description One generated tutorial block; ``payload`` follows ``renderer``'s contract.
         */
        TutorialBlockOut: {
            /** Id */
            id: number;
            /** Subtopic Id */
            subtopic_id: number;
            /** Recipe Id */
            recipe_id: string;
            guidance_level: components["schemas"]["GuidanceLevel"];
            renderer: components["schemas"]["TutorialRenderer"];
            /** Payload */
            payload: {
                [key: string]: unknown;
            };
            /** Chunk Ids */
            chunk_ids: string[];
            status: components["schemas"]["TutorialBlockStatus"];
            /** Error */
            error: string | null;
            /** Model */
            model: string;
            /**
             * Created At
             * Format: date-time
             */
            created_at: string;
        };
        /**
         * TutorialBlockStatus
         * @description A generated tutorial block: ``DRAFT`` until the professor decides its recipe (Phase 6);
         *     ``FAILED`` when its payload stayed invalid after the one repair retry.
         * @enum {string}
         */
        TutorialBlockStatus: "draft" | "failed" | "approved" | "rejected";
        /**
         * TutorialPregenerationPlan
         * @description ``200`` for ``dry_run``. ``generation_calls`` counts first attempts; an invalid block
         *     gets one repair retry, so at most ``generation_calls * max_attempts_per_block``.
         */
        TutorialPregenerationPlan: {
            /** Planned */
            planned: components["schemas"]["PlannedTutorialBlock"][];
            /** Blocks To Create */
            blocks_to_create: number;
            /** Already Made */
            already_made: number;
            /** Generation Calls */
            generation_calls: number;
            /** Max Attempts Per Block */
            max_attempts_per_block: number;
        };
        /**
         * TutorialPregenerationRequest
         * @description ``POST /api/tutorial-pregeneration``: every missing block of a taxonomy.
         */
        TutorialPregenerationRequest: {
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Recipe Ids */
            recipe_ids?: string[] | null;
            /**
             * Dry Run
             * @default false
             */
            dry_run: boolean;
        };
        /**
         * TutorialRecipe
         * @description One recipe in a subject's library.
         *
         *     ``id`` is stable and namespaced by subject (``py.code_trace_stepper``): blocks store it and
         *     per-recipe stats key on it, so it is never renamed.
         */
        TutorialRecipe: {
            /** Id */
            id: string;
            /** Subject */
            subject: string;
            /** Name */
            name: string;
            /** Summary */
            summary: string;
            renderer: components["schemas"]["TutorialRenderer"];
            /**
             * Prompt
             * @default
             */
            prompt: string;
            /** Guidance Levels */
            guidance_levels: components["schemas"]["GuidanceLevel"][];
            /** Inputs */
            inputs?: components["schemas"]["RecipeInput"][];
            tool?: components["schemas"]["RecipeTool"] | null;
            /** Checks */
            checks?: components["schemas"]["RecipeCheck"][];
        };
        /** TutorialRecipeDecisionOut */
        TutorialRecipeDecisionOut: {
            /** Recipe Id */
            recipe_id: string;
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Approved */
            approved: boolean;
            /** Blocks Changed */
            blocks_changed: number;
        };
        /**
         * TutorialRecipeDecisionRequest
         * @description ``PUT /api/tutorial-recipes/{recipe_id}/decision``: approve or reject a recipe.
         */
        TutorialRecipeDecisionRequest: {
            /** Curriculum Version Id */
            curriculum_version_id: number;
            /** Approved */
            approved: boolean;
        };
        /**
         * TutorialRecipeListResponse
         * @description ``GET /api/tutorial-recipes``: the recipes of the course's subject.
         */
        TutorialRecipeListResponse: {
            /** Subject */
            subject: string;
            /** Recipes */
            recipes: components["schemas"]["TutorialRecipe"][];
            /** Decisions */
            decisions?: {
                [key: string]: boolean;
            };
            /** Stats */
            stats?: {
                [key: string]: components["schemas"]["TutorialRecipeStatsOut"];
            };
            /**
             * Live
             * @default false
             */
            live: boolean;
            /** Needs Video */
            needs_video?: string[];
        };
        /**
         * TutorialRecipeStatsOut
         * @description How a recipe has done: professors' decisions and students' next answers.
         */
        TutorialRecipeStatsOut: {
            /** Decided */
            decided: number;
            /** Approval Rate */
            approval_rate: number | null;
            /** Outcomes */
            outcomes: number;
            /** Next Correct Rate */
            next_correct_rate: number | null;
            /** Weight */
            weight: number;
        };
        /**
         * TutorialRenderer
         * @description How the frontend draws a tutorial block (Phase 5). Few and trusted: each has a payload
         *     contract (``app/tutorials/renderers.py``) and one frontend component.
         * @enum {string}
         */
        TutorialRenderer: "markdown" | "mermaid" | "chartjs" | "html" | "video_clip";
        /**
         * TypeCalibrationOut
         * @description One question type's four-cell report (ADR-034).
         *
         *     The type is the unit a professor would authorise, because the instruction
         *     the generator follows is per type (ADR-033). A pooled figure describes a
         *     mixture of generators and authorises none of them.
         */
        TypeCalibrationOut: {
            question_type: components["schemas"]["QuestionType"] | null;
            report: components["schemas"]["CalibrationResultsResponse"];
            check_report: components["schemas"]["CalibrationResultsResponse"];
            /** Pairs */
            pairs: components["schemas"]["CalibrationPairOut"][];
        };
        /** TypeInstructionListResponse */
        TypeInstructionListResponse: {
            /** Instructions */
            instructions: components["schemas"]["TypeInstructionOut"][];
        };
        /**
         * TypeInstructionOut
         * @description What the generator is told for one question type (ADR-033, ADR-063).
         *
         *     ``instruction`` is the shipped text plus the type's **active** guidelines, ``rules`` their
         *     texts, and ``learned`` whether there is any. ``review_count`` is the distinct reviews
         *     behind them; ``available_reviews`` how many reviews of the type exist.
         */
        TypeInstructionOut: {
            question_type: components["schemas"]["QuestionType"];
            /** Instruction */
            instruction: string;
            /** Rules */
            rules: string[];
            /** Learned */
            learned: boolean;
            /** Review Count */
            review_count: number;
            /** Available Reviews */
            available_reviews: number;
            /** Updated At */
            updated_at: string | null;
        };
        /** TypeVisibilityCount */
        TypeVisibilityCount: {
            question_type: components["schemas"]["QuestionType"];
            /** Approved */
            approved: number;
            /** Hidden */
            hidden: number;
        };
        /**
         * UpdateCustomJudgeRequest
         * @description ``PATCH /api/custom-judges/{id}``: only the fields sent are changed.
         */
        UpdateCustomJudgeRequest: {
            /** Rule Text */
            rule_text?: string | null;
            kind?: components["schemas"]["CustomJudgeKind"] | null;
            /** Pattern */
            pattern?: string | null;
            /** Enabled */
            enabled?: boolean | null;
        };
        /** UpdateQuizRequest */
        UpdateQuizRequest: {
            /** Title */
            title?: string | null;
            /** Description */
            description?: string | null;
        };
        /**
         * UserCreate
         * @description What a registration posts: an email and a password, nothing else.
         *
         *     Narrower than ``BaseUserCreate``, so the public schema does not even list
         *     ``is_superuser``/``is_verified``/``is_active``. A body that sends them anyway has them
         *     ignored here, and ``create(safe=True)`` would drop them regardless.
         */
        UserCreate: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
        };
        /**
         * UserRead
         * @description The account as the API shows it.
         */
        UserRead: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /**
             * Email
             * Format: email
             */
            email: string;
            /**
             * Is Active
             * @default true
             */
            is_active: boolean;
            /**
             * Is Superuser
             * @default false
             */
            is_superuser: boolean;
            /**
             * Is Verified
             * @default false
             */
            is_verified: boolean;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
            /** Input */
            input?: unknown;
            /** Context */
            ctx?: Record<string, never>;
        };
        /**
         * VideoAvailability
         * @description Whether a YouTube source can still be played in an embedded player (Task 30).
         *
         *     Set at import and by the periodic check (``app/jobs/video_availability.py``); a clip of a
         *     video that is not ``AVAILABLE`` is not shown to students.
         * @enum {string}
         */
        VideoAvailability: "available" | "unavailable" | "not_embeddable" | "unknown";
        /**
         * WarningSeverity
         * @description Whether a warning describes a defect or merely states a fact.
         *
         *     Only ``DEFECT`` warnings make a book ``PARTIAL``. Without this split, a
         *     document that simply carries no page numbers would be flagged forever, and a
         *     badge that is always on teaches the professor to ignore it.
         * @enum {string}
         */
        WarningSeverity: "defect" | "info";
        /** WhoAmIOut */
        WhoAmIOut: {
            /**
             * Role
             * @enum {string}
             */
            role: "professor" | "student";
            /** Email */
            email: string;
            /** Name */
            name: string;
            /**
             * External Id
             * Format: uuid
             */
            external_id: string;
        };
        /**
         * WholeBookSpec
         * @description One instruction for every chunk of a book's current version.
         */
        WholeBookSpec: {
            /** Book Id */
            book_id: number;
            /**
             * Easy
             * @default 0
             */
            easy: number;
            /**
             * Medium
             * @default 0
             */
            medium: number;
            /**
             * Hard
             * @default 0
             */
            hard: number;
            /** Question Types */
            question_types?: components["schemas"]["QuestionType"][];
        };
        /** XYPoint */
        XYPoint: {
            /** X */
            x: number;
            /** Y */
            y: number;
        };
        /**
         * YouTubeImportRequest
         * @description A YouTube video to import from its transcript (Task 30).
         *
         *     ``transcript`` is the professor's paste, used when fetching it failed; empty means fetch.
         */
        YouTubeImportRequest: {
            /** Url */
            url: string;
            /**
             * Title
             * @default
             */
            title: string;
            /**
             * Transcript
             * @default
             */
            transcript: string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    health_api_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HealthResponse"];
                };
            };
        };
    };
    config_api_config_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConfigResponse"];
                };
            };
        };
    };
    counts_api_counts_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CountsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    auth_cookie_login_api_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/x-www-form-urlencoded": components["schemas"]["Body_auth_cookie_login_api_auth_login_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description No Content */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    auth_cookie_logout_api_auth_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description No Content */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Missing token or inactive user. */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    register_register_api_auth_register_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UserCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserRead"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    verify_request_token_api_auth_request_verify_token_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Body_verify_request_token_api_auth_request_verify_token_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    verify_verify_api_auth_verify_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Body_verify_verify_api_auth_verify_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserRead"];
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_forgot_password_api_auth_forgot_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Body_reset_forgot_password_api_auth_forgot_password_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_reset_password_api_auth_reset_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Body_reset_reset_password_api_auth_reset_password_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Bad Request */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorModel"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_auth_mode_api_auth_mode_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthModeOut"];
                };
            };
        };
    };
    whoami_api_auth_whoami_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WhoAmIOut"];
                };
            };
        };
    };
    read_current_user_api_auth_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurrentUserOut"];
                };
            };
        };
    };
    list_courses_api_courses_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CourseListResponse"];
                };
            };
        };
    };
    create_course_api_courses_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CourseCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CourseOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    courses_overview_api_courses_overview_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CoursesOverviewResponse"];
                };
            };
        };
    };
    assessment_catalog_api_courses_catalog_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AssessmentCatalogResponse"];
                };
            };
        };
    };
    get_course_api_courses__course_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CourseOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_course_api_courses__course_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CourseUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CourseOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_books_api_books_get: {
        parameters: {
            query?: {
                limit?: number;
                usable_only?: boolean;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BookListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_book_api_books_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_book_api_books_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobStartedResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_youtube_api_books_youtube_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["YouTubeImportRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BookImportResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_book_version_api_books__book_id__versions_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                book_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_book_version_api_books__book_id__versions_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobStartedResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_book_api_books__book_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                book_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BookDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_book_api_books__book_id__delete: {
        parameters: {
            query?: {
                force?: boolean;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                book_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BookDeletion"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_book_api_books__book_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                book_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BookMetadataUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BookSummary"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_book_source_api_books__book_id__source_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                book_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_versions_api_curriculum_versions_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurriculumListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_taxonomy_api_curriculum_versions_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_taxonomy_api_curriculum_versions_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurriculumVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    draft_with_ai_api_curriculum_drafts_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TaxonomyDraftRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaxonomyDraftResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    document_guide_api_curriculum_document_guide_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaxonomyDocumentGuide"];
                };
            };
        };
    };
    get_approved_api_curriculum_approved_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurriculumVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_version_api_curriculum_versions__version_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurriculumVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_version_api_curriculum_versions__version_id__delete: {
        parameters: {
            query?: {
                force?: boolean;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurriculumVersionDeletion"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_version_api_curriculum_versions__version_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CurriculumVersionLabelUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurriculumVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_tree_api_curriculum_versions__version_id__tree_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TreeUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurriculumVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    activate_version_api_curriculum_versions__version_id__activate_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurriculumVersionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_topic_api_curriculum_topics__topic_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                topic_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CurriculumItemLabelUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TopicOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_subtopic_api_curriculum_subtopics__subtopic_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                subtopic_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubtopicDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_subtopic_api_curriculum_subtopics__subtopic_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                subtopic_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CurriculumItemLabelUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubtopicSummary"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_questions_api_questions_get: {
        parameters: {
            query?: {
                limit?: number;
                status?: components["schemas"]["QuestionStatus"][] | null;
                curriculum_version_id?: number | null;
                topic_id?: number[] | null;
                chunk_id?: string | null;
                run_id?: string | null;
                blueprint_id?: string[] | null;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    review_queue_api_questions_review_queue_get: {
        parameters: {
            query?: {
                after?: number | null;
                mode?: "all" | "scoreable";
                curriculum_version_id?: number | null;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReviewQueueResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_question_api_questions__question_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                question_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    regenerate_figure_copy_api_questions__question_id__copies__ordinal__regenerate_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                question_id: number;
                ordinal: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_generation_run_api_generation_runs_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GenerationRunRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GenerationRunStarted"] | components["schemas"]["GenerationRunPlan"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_review_api_questions__question_id__review_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                question_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReviewRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReviewOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_reviews_api_reviews_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReviewListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    review_stats_api_reviews_stats_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReviewStatsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_instructions_api_instructions_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TypeInstructionListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_guidelines_api_guidelines_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuidelineListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    confirm_api_guidelines__guideline_id__confirm_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                guideline_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuidelineOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_api_guidelines__guideline_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                guideline_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GuidelineOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_judge_prompts_api_judge_prompts_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JudgePromptListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    judge_stats_api_judge_prompts_stats_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JudgeStatsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_judge_prompt_api_judge_prompts__metric__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                metric: components["schemas"]["JudgeMetricId"];
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["JudgePromptRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JudgePromptSaveResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revert_judge_prompt_api_judge_prompts__metric__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                metric: components["schemas"]["JudgeMetricId"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JudgePromptSaveResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    refresh_api_judge_prompts__metric__refresh_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                metric: components["schemas"]["JudgeMetricId"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JudgePromptRefreshResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    judge_scorecard_api_judges_scorecard_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JudgeScorecardResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    calibration_results_api_calibration_results_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CalibrationResultsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    calibration_pairs_api_calibration_pairs_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CalibrationPairsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    calibration_quadrant_api_calibration_quadrant_get: {
        parameters: {
            query?: {
                rubric_version?: string | null;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CalibrationQuadrantResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    agreement_trend_api_calibration_trend_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgreementTrendResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    coverage_api_coverage_get: {
        parameters: {
            query?: {
                set_version_id?: number | null;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CoverageReportResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_question_sets_api_question_sets_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionSetListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_set_api_question_sets_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateQuestionSetRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionSetOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_taxonomy_links_api_question_sets_taxonomy_links_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaxonomyLinkListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sync_taxonomy_set_api_question_sets_taxonomy__curriculum_version_id__sync_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                curriculum_version_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionSetOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_chunks_api_chunks_get: {
        parameters: {
            query: {
                book_id: number;
                /** @description Only chunks covering this page. */
                page?: number | null;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChunkListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    search_chunks_api_chunks_search_get: {
        parameters: {
            query?: {
                /** @description Free-text query. */
                q?: string | null;
                /** @description Curriculum subtopic; its topic + name + description becomes the query. */
                subtopic_id?: number | null;
                /** @description Search this book only. */
                book_id?: number | null;
                top_k?: number;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RetrievedChunkOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    chunk_outline_api_chunks_outline_get: {
        parameters: {
            query: {
                book_id: number;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChunkOutlineResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_chunk_api_chunks__chunk_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                chunk_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChunkOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_styles_api_styles_get: {
        parameters: {
            query?: {
                subject?: string | null;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StyleListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_course_style_api_styles_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateCourseStyleRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionStyle"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_style_api_styles__style_id__export_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                style_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/yaml": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    suggest_api_setup_suggest_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SuggestSetupRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SetupSuggestion"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    current_setup_api_setup_get: {
        parameters: {
            query: {
                curriculum_version_id: number;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CurrentSetupResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_setup_api_setup_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SaveSetupRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SaveSetupResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    question_visibility_api_question_visibility_get: {
        parameters: {
            query?: {
                curriculum_version_id?: number | null;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionVisibilityResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_question_visibility_api_question_visibility_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SetQuestionVisibilityRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SetQuestionVisibilityResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_round_api_rounds__round_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                round_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GenerationRoundOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_custom_judges_api_custom_judges_get: {
        parameters: {
            query: {
                curriculum_version_id: number;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CustomJudgeListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_custom_judge_api_custom_judges_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateCustomJudgeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CustomJudgeOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_custom_judge_api_custom_judges__judge_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                judge_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateCustomJudgeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CustomJudgeOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_jobs_api_jobs_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_job_api_jobs__job_id__cancel_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    retry_job_api_jobs__job_id__retry_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobStartedResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_settings_api_settings_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ModelSettingsResponse"];
                };
            };
        };
    };
    set_route_api_settings_route_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RouteUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ModelSettingsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_provider_settings_api_settings_providers__provider__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                provider: components["schemas"]["LLMProvider"];
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProviderUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ModelSettingsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_provider_settings_api_settings_providers__provider__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                provider: components["schemas"]["LLMProvider"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ModelSettingsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    provider_models_api_settings_models_get: {
        parameters: {
            query?: {
                provider?: components["schemas"]["LLMProvider"];
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProviderModel"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    test_settings_api_settings__role__test_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                role: components["schemas"]["ModelRole"];
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoleSettingsUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SettingsTestResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_settings_api_settings__role__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                role: components["schemas"]["ModelRole"];
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RoleSettingsSave"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoleSettingsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_settings_api_settings__role__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                role: components["schemas"]["ModelRole"];
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RoleSettingsResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_recipes_api_tutorial_recipes_get: {
        parameters: {
            query?: {
                curriculum_version_id?: number | null;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TutorialRecipeListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    decide_api_tutorial_recipes__recipe_id__decision_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                recipe_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TutorialRecipeDecisionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TutorialRecipeDecisionOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_blocks_api_tutorial_blocks_get: {
        parameters: {
            query?: {
                subtopic_id?: number | null;
                curriculum_version_id?: number | null;
                recipe_id?: string | null;
                limit?: number;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TutorialBlockOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_block_api_tutorial_blocks_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GenerateTutorialBlockRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TutorialBlockOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pregenerate_api_tutorial_pregeneration_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TutorialPregenerationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobStartedResponse"] | components["schemas"]["TutorialPregenerationPlan"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    retire_block_api_tutorial_blocks__block_id__retire_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                block_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TutorialBlockOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_recipes_api_experimental_recipes_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExperimentalRecipeOut"][];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_api_experimental_recipes_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExperimentalRecipeYaml"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExperimentalRecipeOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    draft_api_experimental_recipes_draft_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExperimentalRecipeDraftRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExperimentalRecipeDraftOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    try_recipe_api_experimental_recipes_try_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExperimentalRecipeTryRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExperimentalRecipeTryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_api_experimental_recipes__row_id__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                row_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ExperimentalRecipeYaml"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExperimentalRecipeOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_api_experimental_recipes__row_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                row_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_agent_api_agent_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_threads_api_agent_threads_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentThreadListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_thread_api_agent_threads__thread_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                thread_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentThreadOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_thread_api_agent_threads__thread_id__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                thread_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AgentThreadSave"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentThreadOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_thread_api_agent_threads__thread_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                thread_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_quizzes_api_quizzes_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizListOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_quiz_api_quizzes_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateQuizRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_quiz_api_quizzes__quiz_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                quiz_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_quiz_api_quizzes__quiz_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                quiz_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_quiz_api_quizzes__quiz_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                quiz_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateQuizRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    publish_quiz_api_quizzes__quiz_id__publish_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                quiz_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    unpublish_quiz_api_quizzes__quiz_id__unpublish_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                quiz_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_questions_api_quizzes__quiz_id__questions_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                quiz_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddQuizQuestionsRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_question_api_quizzes__quiz_id__questions__quiz_question_id__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                quiz_id: number;
                quiz_question_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["QuizQuestionIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_question_api_quizzes__quiz_id__questions__quiz_question_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                quiz_id: number;
                quiz_question_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizDetailOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_participants_api_courses__course_id__study_participants_csv_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_responses_api_courses__course_id__study_responses_csv_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_adaptive_practice_api_courses__course_id__study_adaptive_practice_csv_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_tutorial_views_api_courses__course_id__study_tutorial_views_csv_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_prod_classroom_api_question_sets_prod_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionSetOut"];
                };
            };
        };
    };
    get_taxonomy_classroom_api_question_sets_taxonomy__curriculum_version_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                curriculum_version_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionSetOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_question_set_api_question_sets__set_version_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                set_version_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionSetOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    classroom_syllabus_api_question_sets__set_version_id__syllabus_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path: {
                set_version_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ClassroomSyllabusOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_students_api_students_get: {
        parameters: {
            query?: {
                search?: string;
                score?: string;
                answered?: string;
                activity?: string;
                curriculum_version_id?: number | null;
                page?: number;
                page_size?: number;
                sort?: ("name" | "email" | "answered" | "average" | "last_active" | "enrolled") | null;
                order?: "asc" | "desc";
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudentListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_student_api_students_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateStudentRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudentIdentityOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    class_summary_api_students_class_summary_get: {
        parameters: {
            query?: {
                curriculum_version_id?: number | null;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ClassSummaryOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    resume_student_api_students_resume_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResumeStudentRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudentResumeOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_student_api_students__student_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                student_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudentOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    student_progress_api_students__student_id__progress_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                student_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudentProgressOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    training_session_progress_api_training_sessions__training_session_id__progress_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path: {
                training_session_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudentProgressOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_training_sessions_api_training_sessions_get: {
        parameters: {
            query: {
                student_id: number;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TrainingSessionListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_training_session_api_training_sessions_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StartTrainingSessionRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TrainingSessionOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_training_session_api_training_sessions__training_session_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path: {
                training_session_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TrainingSessionOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    next_question_api_training_sessions__training_session_id__next_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path: {
                training_session_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ServedQuestionOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    request_live_question_api_training_sessions__training_session_id__live_question_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path: {
                training_session_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ServedQuestionOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    answer_attempt_api_attempts__attempt_id__answer_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path: {
                attempt_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AnswerRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnsweredOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_attempt_code_api_attempts__attempt_id__run_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path: {
                attempt_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RunCodeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RunCodeOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_attempt_api_attempts__attempt_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path: {
                attempt_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AttemptOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    review_attempt_api_attempts__attempt_id__review_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path: {
                attempt_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuestionDetail"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    end_training_session_api_training_sessions__training_session_id__end_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Student-Token"?: string | null;
            };
            path: {
                training_session_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TrainingSessionOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    signup_api_study__course_id__signup_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudySignupRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudyParticipantOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    login_api_study__course_id__login_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudyLoginRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudyParticipantOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    forgot_password_api_study__course_id__password_forgot_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudyForgotPasswordRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_password_api_study__course_id__password_reset_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudyResetPasswordRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudyParticipantOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    logout_api_study__course_id__logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: {
                atstudy?: string | null;
            };
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    me_api_study__course_id__me_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: {
                atstudy?: string | null;
            };
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudyParticipantOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    join_api_study__course_id__join_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudyParticipantOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_profile_api_study__course_id__profile_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudyProfileRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudyParticipantOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_step_api_study__course_id__steps__step__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
                step: "consent" | "demographics" | "pretest" | "practice" | "posttest" | "survey";
            };
            cookie?: {
                atstudy?: string | null;
            };
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudyStepRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudyParticipantOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    learner_api_study__course_id__learner_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: {
                atstudy?: string | null;
            };
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudyLearnerOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    mine_api_study_mine_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudyMembershipOut"][];
                };
            };
        };
    };
    student_quiz_list_api_student_quizzes_courses__course_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudentQuizListOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    student_quiz_api_student_quizzes__quiz_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                quiz_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudentQuizOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    student_topic_api_student_quizzes__quiz_id__topics__topic_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                quiz_id: number;
                topic_id: number;
            };
            cookie?: {
                atstudy?: string | null;
            };
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StudentTopicQuizOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    answer_question_api_student_quizzes__quiz_id__questions__quiz_question_id__answer_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                quiz_id: number;
                quiz_question_id: number;
            };
            cookie?: {
                atstudy?: string | null;
            };
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["QuizAnswerRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["QuizAnswerOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_question_code_api_student_quizzes__quiz_id__questions__quiz_question_id__run_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                quiz_id: number;
                quiz_question_id: number;
            };
            cookie?: {
                atstudy?: string | null;
            };
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RunCodeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RunCodeOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_figure_api_figures__course_id___name__svg_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rerun_preview_api_evaluation_rerun_preview_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JudgeRerunPreviewOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_batch_runs_api_evaluation_batch_runs_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BatchRunListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    submit_batch_run_api_evaluation_batch_runs_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["SubmitBatchRunRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubmitBatchRunResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_batch_run_api_evaluation_batch_runs__run_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JudgeBatchRunOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    poll_batch_run_api_evaluation_batch_runs__run_id__poll_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PollBatchRunResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    question_evaluations_api_questions__question_id__evaluations_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Course-Id"?: number | null;
            };
            path: {
                question_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EvaluationHistoryResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
