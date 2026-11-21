window.__ModuleLoader__.load({
  id: 'utech-dsh-test-bundle',
  factory(require) {
    const React = require('react')
    return {
      inject: ['slots'],
      apply(ctx) {
        ctx.slots.inject('main', () => ctx.slots.register(
          { name: 'main', key: 'utech-fixture' },
          () => {
            const [result, setResult] = React.useState('')
            return React.createElement('div', { id: 'utech-fixture-page' },
              React.createElement('button', {
                type: 'button',
                onClick: async () => {
                  const response = await fetch('/utech-fixture/ready')
                  setResult((await response.json()).marker)
                },
              }, 'Run fixture action'),
              React.createElement('output', {}, result),
            )
          },
        ))
      },
    }
  },
})
