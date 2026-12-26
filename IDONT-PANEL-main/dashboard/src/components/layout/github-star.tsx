import i18n from 'i18next'
import { useTheme } from '@/app/providers/theme-provider'
import { REPO_URL } from '@/constants/Project'
import GitHubButton from 'react-github-btn'

export const GithubStar = () => {
  const { theme } = useTheme()
  const gBtnColor = theme === 'dark' ? 'dark_dimmed' : theme
  return (
    <GitHubButton
      href={REPO_URL}
      data-color-scheme={`no-preference: ${gBtnColor}; light: ${gBtnColor}; dark: ${gBtnColor};`}
      data-size="large"
      data-show-count="true"
      aria-label={i18n.t('hc.s9')}
    >
      {i18n.t('hc.s3')}
    </GitHubButton>
  )
}
