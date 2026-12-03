import { createContext, useContext, useMemo, useState } from 'react'

const USERS_KEY = 'accessly_users'
const SESSION_KEY = 'accessly_session'
const AuthContext = createContext(null)

const readStorage = (key, fallback) => {
  try {
    const value = localStorage.getItem(key)
    return value ? JSON.parse(value) : fallback
  } catch {
    return fallback
  }
}

export function AuthProvider({ children }) {
  const [users, setUsers] = useState(() => readStorage(USERS_KEY, []))
  const [currentUser, setCurrentUser] = useState(() => readStorage(SESSION_KEY, null))

  const signup = ({ name, username, email, password }) => {
    const normalizedUsername = username.trim().toLowerCase()
    const normalizedEmail = email.trim().toLowerCase()

    if (normalizedUsername === 'admin') throw new Error('This username is reserved.')
    if (users.some((user) => user.username === normalizedUsername)) throw new Error('That username is already in use.')
    if (users.some((user) => user.email === normalizedEmail)) throw new Error('An account with this email already exists.')

    const newUser = {
      id: crypto.randomUUID(),
      name: name.trim(),
      username: normalizedUsername,
      email: normalizedEmail,
      password,
      role: 'user',
      canUpload: true,
      createdAt: new Date().toISOString(),
    }
    const nextUsers = [...users, newUser]
    setUsers(nextUsers)
    localStorage.setItem(USERS_KEY, JSON.stringify(nextUsers))
    return newUser
  }

  const login = (username, password) => {
    const normalizedUsername = username.trim().toLowerCase()
    let user

    if (normalizedUsername === 'admin' && password === 'admin') {
      user = { id: 'super-admin', name: 'Super Admin', username: 'admin', role: 'admin' }
    } else {
      user = users.find((item) => item.username === normalizedUsername && item.password === password)
    }

    if (!user) throw new Error('Invalid username or password.')
    const safeUser = { id: user.id, name: user.name, username: user.username, email: user.email, role: user.role, canUpload: user.canUpload !== false }
    setCurrentUser(safeUser)
    localStorage.setItem(SESSION_KEY, JSON.stringify(safeUser))
    return safeUser
  }

  const logout = () => {
    setCurrentUser(null)
    localStorage.removeItem(SESSION_KEY)
  }

  const updateUser = (userId, updates) => {
    const target = users.find((user) => user.id === userId)
    if (!target) throw new Error('User not found.')
    const nextUsername = (updates.username ?? target.username).trim().toLowerCase()
    if (nextUsername === 'admin') throw new Error('This username is reserved.')
    if (users.some((user) => user.id !== userId && user.username === nextUsername)) throw new Error('That username is already in use.')
    const nextUsers = users.map((user) => user.id === userId ? { ...user, ...updates, username: nextUsername } : user)
    setUsers(nextUsers)
    localStorage.setItem(USERS_KEY, JSON.stringify(nextUsers))
  }

  const deleteUser = (userId) => {
    const nextUsers = users.filter((user) => user.id !== userId)
    setUsers(nextUsers)
    localStorage.setItem(USERS_KEY, JSON.stringify(nextUsers))
  }

  const value = useMemo(() => ({ users, currentUser, signup, login, logout, updateUser, deleteUser }), [users, currentUser])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
