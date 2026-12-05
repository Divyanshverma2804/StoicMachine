import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import * as api from '../lib/api'

export const useTemplates = () =>
  useQuery({ queryKey: ['templates'], queryFn: api.fetchTemplates, staleTime: 10000 })

export const useTemplateOptions = () =>
  useQuery({ queryKey: ['templateOptions'], queryFn: api.fetchTemplateOptions, staleTime: 30000 })

export const useTemplate = (id) =>
  useQuery({ queryKey: ['template', id], queryFn: () => api.fetchTemplate(id), enabled: !!id })

export const useRerender = () => {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, ...body }) => api.rerenderJob(id, body),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['jobs'] }); toast.success('queued for re-render') },
    onError: (e) => toast.error(api.errorText(e, 're-render failed'), { duration: 5000 }),
  })
}
