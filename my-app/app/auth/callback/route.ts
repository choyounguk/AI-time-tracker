import { NextResponse, type NextRequest } from 'next/server'
import { createClient } from '@/lib/supabase/server'

const DESKTOP_CALLBACK_ALLOWLIST = /^http:\/\/localhost:53682\/callback$/

export async function GET(request: NextRequest) {
  const { searchParams, origin } = new URL(request.url)
  const code = searchParams.get('code')
  const isDesktop = searchParams.get('desktop') === '1'
  const desktopCallback = searchParams.get('callback') || ''

  if (!code) {
    return NextResponse.redirect(`${origin}/auth?error=auth_callback_failed`)
  }

  const supabase = await createClient()
  const { data, error } = await supabase.auth.exchangeCodeForSession(code)
  if (error || !data.session) {
    return NextResponse.redirect(`${origin}/auth?error=auth_callback_failed`)
  }

  if (isDesktop) {
    if (!DESKTOP_CALLBACK_ALLOWLIST.test(desktopCallback)) {
      return new NextResponse('Invalid desktop callback URL', { status: 400 })
    }
    const params = new URLSearchParams({
      access_token: data.session.access_token,
      refresh_token: data.session.refresh_token,
      expires_at: String(data.session.expires_at ?? 0),
    })
    return NextResponse.redirect(`${desktopCallback}?${params.toString()}`)
  }

  return NextResponse.redirect(`${origin}/dashboard`)
}
