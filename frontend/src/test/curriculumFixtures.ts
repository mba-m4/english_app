import type { DueExercise, Exercise, Lesson, LessonSummary, Syllabus } from '../types/curriculum'

const summary = (id: number, label: string, title: string, more: Partial<LessonSummary> = {}) => ({
  id,
  label,
  title,
  cefr: 'B1',
  focus: false,
  written: false,
  read: false,
  ...more,
})

export const grammar: Syllabus = {
  course: 'grammar',
  chapters: [
    {
      id: 1,
      key: null,
      label: '第1章',
      title: '文の基本',
      personal: false,
      lessons: [
        summary(11, '1.', '文型と語順', { cefr: 'A2', written: true, read: true }),
        summary(12, '2.', '主語と動詞の一致', { focus: true, written: true }),
      ],
    },
    {
      id: 2,
      key: null,
      label: '第2章',
      title: '時制',
      personal: false,
      lessons: [summary(13, '3.', '現在完了', { focus: true })],
    },
    {
      id: 3,
      key: 'personal',
      label: 'あなた専用',
      title: 'あなた専用',
      personal: true,
      lessons: [],
    },
  ],
}

export const ielts: Syllabus = {
  course: 'ielts',
  chapters: [
    {
      id: 20,
      key: 'writing_task1',
      label: 'Writing Task 1',
      title: 'Writing Task 1',
      personal: false,
      lessons: [],
    },
    {
      id: 21,
      key: 'writing_task2',
      label: 'Writing Task 2',
      title: 'Writing Task 2',
      personal: false,
      lessons: [summary(31, '1.', 'Task 2 の全体像', { cefr: null, written: true })],
    },
  ],
}

export const lesson: Lesson = {
  id: 12,
  course: 'grammar',
  chapter_id: 1,
  chapter_key: null,
  chapter_title: '文の基本',
  label: '第1章 2.',
  title: '主語と動詞の一致',
  cefr: 'B1',
  goal: '',
  focus: true,
  body: '## ひとことで\n\n主語が**複数**なら動詞も複数。\n\n| 主語 | 動詞 |\n| --- | --- |\n| everyone | is |',
  notes: '### Q. the number of は？\n\n単数扱い。',
  read: false,
  updated_at: '2026-12-19T10:00:00',
  exercise_count: 5,
  prev_id: 11,
  next_id: 13,
}

export const emptySlot: Lesson = {
  ...lesson,
  id: 13,
  chapter_id: 2,
  chapter_title: '時制',
  label: '第2章 3.',
  title: '現在完了',
  body: null,
  notes: '',
  prev_id: 12,
  next_id: null,
}

const exercise = (id: number, more: Partial<Exercise>): Exercise => ({
  id,
  lesson_id: 12,
  kind: 'fill',
  prompt: '',
  choices: [],
  origin: '',
  due_on: null,
  ...more,
})

export const exercises: Exercise[] = [
  exercise(1, { kind: 'choice', prompt: 'Everyone ___ here.', choices: ['is', 'are'] }),
  exercise(2, { kind: 'fill', prompt: 'The number of students ___ (be) rising.' }),
  exercise(3, {
    kind: 'correct',
    prompt: 'There is many disadvantages.',
    origin: '12/18 の日記より',
  }),
  exercise(4, {
    kind: 'reorder',
    prompt: '私のオフィスの人たちは親切だ',
    choices: ['The people', 'in my office', 'are', 'kind'],
  }),
  exercise(5, { kind: 'transform', prompt: '受動態に: They built this bridge in 1990.' }),
]

export const dueExercise: DueExercise = {
  ...exercises[0],
  due_on: '2026-12-19',
  lesson: { id: 12, label: '第1章 2.', title: '主語と動詞の一致' },
}
