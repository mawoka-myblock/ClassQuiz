// SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
//
// SPDX-License-Identifier: MPL-2.0

export enum ElementTypes {
	Text = 'TEXT', // eslint-disable-line no-unused-vars
	Headline = 'HEADLINE', // eslint-disable-line no-unused-vars
	Image = 'IMAGE', // eslint-disable-line no-unused-vars
	Rectangle = 'RECTANGLE', // eslint-disable-line no-unused-vars
	Circle = 'CIRCLE' // eslint-disable-line no-unused-vars
}

export interface PublicQuizTemplate {
	title: string;
	id: string;
	template: QuizTemplate;
}
export interface QuizTemplate {
	background_color?: string;
	background_image?: string;
	cover_image?: string;
	answer_colors: (string | null)[];
}

export interface QuizData {
	quiz_id: string;
	description: string;
	title: string;
	questions: Question[];
	game_id: string;
	game_pin: string;
	started: boolean;
	cover_image?: string;
	background_color?: string;
	background_image?: string;
	likes: number;
	dislikes: number;
	plays: number;
	views: number;
}

export interface PlayGame extends Omit<QuizData, 'likes' | 'dislikes' | 'plays' | 'views'> {
	user_id: string;
	captcha_enabled: boolean;
	game_mode?: string;
	current_question: number;
	custom_field?: string;
	question_show: boolean;
	translations?: { [lng: string]: Question[] };
	meta_translations?: { [lng: string]: { title: string; description: string } };
	default_language?: string;
	allow_avatars: boolean;
}

export interface PublicQuiz extends QuizData {
	user_id: { id: string; username: string };
	imported_from_kahoot?: boolean;
	id: string;
	kahoot_id?: string;
	translations?: { [lng: string]: Question[] };
	meta_translations?: { [lng: string]: { title: string; description: string } };
	default_language?: string;
}

export interface SetQuestionNumber {
	question_index: number;
	question: ReturnQuestion;
	question_translations?: { [lng: string]: ReturnQuestion };
	time_left?: number; // only on rejoin
}

export interface ReturnQuestion extends Omit<Question, 'answers'> {
	answers: ABCDAnswerWithoutSolution[] | RangeQuizAnswerWithoutSolution | VotingAnswer[];
}

export interface PlayGamePlayer {
	description: string;
	title: string;
	game_id: string;
	game_pin: string;
	started: boolean;
	captcha_enabled: boolean;
	cover_image?: string;
	game_mode?: string;
	current_question: number;
	background_color?: string;
	background_image?: string;
	custom_field?: string;
	question_show: boolean;
	meta_translations?: { [lng: string]: { title: string; description: string } };
	default_language?: string;
	allow_avatars: boolean;
}
export enum QuizQuestionType {
	ABCD = 'ABCD', // eslint-disable-line no-unused-vars
	RANGE = 'RANGE', // eslint-disable-line no-unused-vars
	VOTING = 'VOTING', // eslint-disable-line no-unused-vars
	SLIDE = 'SLIDE', // eslint-disable-line no-unused-vars
	TEXT = 'TEXT', // eslint-disable-line no-unused-vars
	ORDER = 'ORDER', // eslint-disable-line no-unused-vars
	CHECK = 'CHECK' // eslint-disable-line no-unused-vars
}

export interface RangeQuizAnswer {
	min: number;
	max: number;
	min_correct: number;
	max_correct: number;
}

export type RangeQuizAnswerWithoutSolution = Omit<RangeQuizAnswer, 'min_correct' | 'max_correctz'>;

export interface TextQuizAnswer {
	answer: string;
	case_sensitive: boolean;
}

export interface OrderQuizAnswer {
	answer: string;
	color?: string;
	id?: number;
}

export interface BaseQuestion {
	question: string;
	time: string;
	type?: QuizQuestionType;
	answers: Answers;
	image?: string;
	hide_results?: boolean;
	score_multiplier?: number;
}

export interface ABCDQuestion extends BaseQuestion {
	type?: QuizQuestionType.ABCD;
	answers: Answer[];
}

export interface RangeQuestion extends BaseQuestion {
	type: QuizQuestionType.RANGE;
	answers: RangeQuizAnswer;
}

export interface VotingQuestion extends BaseQuestion {
	type: QuizQuestionType.VOTING;
	answers: VotingAnswer[];
}
export interface TextQuestion extends BaseQuestion {
	type: QuizQuestionType.TEXT;
	answers: TextQuizAnswer[];
}
export interface OrderQuestion extends BaseQuestion {
	type: QuizQuestionType.ORDER;
	answers: OrderQuizAnswer[];
}

export interface CheckQuestion extends BaseQuestion {
	type: QuizQuestionType.CHECK;
	answers: Answer[];
}
export interface SlideQuestion extends BaseQuestion {
	type: QuizQuestionType.SLIDE;
	answers: string;
}

export type Question =
	| ABCDQuestion
	| RangeQuestion
	| VotingQuestion
	| TextQuestion
	| OrderQuestion
	| CheckQuestion
	| SlideQuestion;

export type QuestionWithoutSlide =
	| ABCDQuestion
	| RangeQuestion
	| VotingQuestion
	| TextQuestion
	| OrderQuestion
	| CheckQuestion
	| SlideQuestion;

export type Answers =
	Answer[] | RangeQuizAnswer | VotingAnswer[] | string | TextQuizAnswer[] | OrderQuizAnswer[];

export interface Answer {
	right: boolean;
	answer: string;
	color?: string;
}

export interface AnswerWithScoreAndTime {
	username: string;
	answer: string;
	right: boolean;
	time_taken: number;
	score: number;
}

export interface AnswerReturnData {
	right: boolean;
	answer: string;
	username: string;
	time_taken: number;
	score: number;
}

export type ABCDAnswerWithoutSolution = Omit<Answer, 'right'>;

export interface VotingAnswer {
	answer: string;
	image?: string;
	color?: string;
}

export interface EditorData {
	public: boolean;
	title: string;
	description: string;
	questions: Question[];
	cover_image?: string;
	background_color?: string;
	background_image?: string;
	translations?: { [lng: string]: Question[] };
	meta_translations?: { [lng: string]: { title: string; description: string } };
	default_language?: string;
}

export interface PrivateImageData {
	id: string;
	uploaded_at: string;
	mime_type: string;
	hash?: string;
	size?: number;
	deleted_at?: string;
	alt_text?: string;
	filename?: string;
	thumbhash?: string;
	server?: string;
	imported: boolean;
	quizzes: { id: string }[];
	quiztivities: { id: string }[];
}

export const DEFAULT_COLORS = ['#D6EDC9', '#B07156', '#7F7057', '#4E6E58'];
