import js from '@eslint/js';
import reactHooks from 'eslint-plugin-react-hooks';
import globals from 'globals';

// The checks that catch real mistakes: an undefined name, a hook called in a
// loop, an effect that reads something it does not list. Style is left to the
// reader; there is no formatter to argue with.
export default [
  { ignores: ['dist/**', 'coverage/**', 'public/**'] },
  js.configs.recommended,
  {
    files: ['**/*.{js,jsx}'],
    languageOptions: {
      ecmaVersion: 2024,
      sourceType: 'module',
      parserOptions: { ecmaFeatures: { jsx: true } },
      globals: { ...globals.browser, ...globals.node },
    },
    plugins: { 'react-hooks': reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      // Loading data in an effect sets "loading" first; that is the point.
      'react-hooks/set-state-in-effect': 'off',
      'no-unused-vars': [
        'error',
        { argsIgnorePattern: '^_', caughtErrors: 'none', ignoreRestSiblings: true },
      ],
    },
  },
  {
    files: ['src/test/**'],
    languageOptions: { globals: { ...globals.vitest } },
  },
];
